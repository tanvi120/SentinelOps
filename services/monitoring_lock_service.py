
from sqlalchemy import text
from sqlalchemy.orm import Session


LOCK_NAMESPACE = 1179799888


def try_acquire_monitoring_lock(
    db: Session,
    app_id: int
) -> bool:
    """
    Try to acquire a PostgreSQL session-level lock
    for one monitored application.

    Returns False if another worker already owns it.
    """

    if db.get_bind().dialect.name != "postgresql":
        return True

    result = db.execute(
        text(
            """
            SELECT pg_try_advisory_lock(
                :namespace,
                :app_id
            )
            """
        ),
        {
            "namespace": LOCK_NAMESPACE,
            "app_id": app_id
        }
    )

    return bool(result.scalar())


def release_monitoring_lock(
    db: Session,
    app_id: int
):
    """
    Release the PostgreSQL session-level monitoring lock.
    """

    if db.get_bind().dialect.name != "postgresql":
        return

    db.execute(
        text(
            """
            SELECT pg_advisory_unlock(
                :namespace,
                :app_id
            )
            """
        ),
        {
            "namespace": LOCK_NAMESPACE,
            "app_id": app_id
        }
    )


class MonitoringLock:
    """
    A per-application monitoring lock held on its OWN dedicated connection.

    A PostgreSQL advisory lock taken with pg_try_advisory_lock() belongs to the
    database *session* (connection), not to a transaction. When it is taken on
    the same SQLAlchemy Session that later commits, the pooled connection is
    handed back after the commit and the unlock runs on a DIFFERENT connection;
    the original connection then keeps the lock forever and every later check
    for that application is silently skipped. Holding the lock on a connection
    that nothing else touches avoids that. If the unlock itself fails, the
    connection is invalidated, which makes PostgreSQL drop the lock.
    """

    def __init__(self, bind, app_id: int):
        self.app_id = app_id
        self.acquired = False
        self._conn = None

        if bind.dialect.name != "postgresql":
            self.acquired = True
            return

        conn = bind.connect()

        try:
            conn = conn.execution_options(isolation_level="AUTOCOMMIT")

            self.acquired = bool(
                conn.execute(
                    text(
                        "SELECT pg_try_advisory_lock(:namespace, :app_id)"
                    ),
                    {"namespace": LOCK_NAMESPACE, "app_id": app_id}
                ).scalar()
            )

        except Exception:
            conn.invalidate()
            conn.close()
            raise

        if self.acquired:
            self._conn = conn
        else:
            conn.close()

    def release(self):
        conn, self._conn = self._conn, None

        if conn is None:
            return

        try:
            unlocked = conn.execute(
                text("SELECT pg_advisory_unlock(:namespace, :app_id)"),
                {"namespace": LOCK_NAMESPACE, "app_id": self.app_id}
            ).scalar()

            if not unlocked:
                conn.invalidate()

        except Exception:
            conn.invalidate()

        finally:
            conn.close()
