"""Real-PostgreSQL concurrency tests: N threads, each with its own session."""

import threading

from sqlalchemy import text

from database.connection import SessionLocal, engine
from models.approval import Approval
from models.execution_record import ExecutionRecord
from models.incident import Incident
from services.approval_service import create_approval_request, decide_approval
from services.execution_service import execute_approved_action
from services.monitoring_lock_service import MonitoringLock
from services.incident_service import create_incident
from tests.helpers import make_action, make_approved, make_app, make_incident

THREADS = 8


def run_concurrently(worker):
    barrier = threading.Barrier(THREADS)
    results = [None] * THREADS
    errors = []

    def target(index):
        session = SessionLocal()
        try:
            barrier.wait(timeout=10)
            results[index] = worker(session)
        except Exception as error:  # noqa: BLE001
            errors.append(error)
        finally:
            session.close()

    threads = [threading.Thread(target=target, args=(i,)) for i in range(THREADS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    return results, errors


def test_concurrent_approval_requests_create_one_pending(db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)

    results, errors = run_concurrently(
        lambda s: create_approval_request(
            s, incident.incident_id, action.action_id, "operator"
        )
    )

    assert errors == []
    assert all(result[0] is not None for result in results)

    db.expire_all()
    pending = db.query(Approval).filter(
        Approval.action_id == action.action_id, Approval.status == "PENDING"
    ).count()
    assert pending == 1
    assert len({result[0].approval_id for result in results}) == 1


def test_concurrent_decisions_allow_exactly_one_winner(db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)
    approval, _ = create_approval_request(
        db, incident.incident_id, action.action_id, "operator"
    )

    decisions = ["APPROVED", "REJECTED"] * (THREADS // 2)
    counter = iter(range(THREADS))
    lock = threading.Lock()

    def worker(session):
        with lock:
            decision = decisions[next(counter)]
        return decide_approval(session, approval.approval_id, decision, "admin", "c")

    results, errors = run_concurrently(worker)

    assert errors == []
    winners = [r for r in results if r[0] is not None]
    assert len(winners) == 1

    db.expire_all()
    stored = db.query(Approval).filter(Approval.approval_id == approval.approval_id).one()
    assert stored.status == winners[0][0].status


def test_concurrent_execution_runs_action_once(db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)
    approval = make_approved(db, incident.incident_id, action.action_id)

    results, errors = run_concurrently(
        lambda s: execute_approved_action(s, approval.approval_id)
    )

    assert errors == []
    succeeded = [r for r in results if r[0] is not None]
    assert len(succeeded) == 1

    db.expire_all()
    rows = db.query(ExecutionRecord).filter(
        ExecutionRecord.action_id == action.action_id
    ).all()
    assert len(rows) == 1
    assert rows[0].status == "SUCCESS"


def test_concurrent_incident_creation_deduplicates(db):
    app = make_app(db)

    results, errors = run_concurrently(
        lambda s: create_incident(
            db=s,
            title="down",
            description="d",
            severity="HIGH",
            fingerprint="same-fp",
            app_id=app.id,
        )
    )

    assert errors == []
    db.expire_all()
    assert db.query(Incident).filter(Incident.fingerprint == "same-fp").count() == 1
    assert len({r.incident_id for r in results}) == 1


def test_same_fingerprint_for_different_apps_is_not_merged(db):
    first = make_app(db, name="a")
    second = make_app(db, name="b")

    one = create_incident(db, "t", "d", "HIGH", "fp", first.id)
    two = create_incident(db, "t", "d", "HIGH", "fp", second.id)

    assert one.incident_id != two.incident_id


def test_monitoring_lock_is_exclusive_and_releasable(pg_ready):
    first = MonitoringLock(engine, 4242)
    second = MonitoringLock(engine, 4242)
    other_app = MonitoringLock(engine, 4243)

    try:
        assert first.acquired is True
        assert second.acquired is False  # another worker owns this app
        assert other_app.acquired is True  # different apps do not block
    finally:
        first.release()
        other_app.release()

    third = MonitoringLock(engine, 4242)
    try:
        assert third.acquired is True  # released lock is reusable
    finally:
        third.release()


def test_monitoring_lock_survives_commits_on_other_sessions(pg_ready, db):
    """Regression: the lock must live on its own connection, not a pooled one."""

    lock = MonitoringLock(engine, 777)
    assert lock.acquired

    for _ in range(5):
        db.execute(text("SELECT 1"))
        db.commit()

    assert MonitoringLock(engine, 777).acquired is False
    lock.release()
    again = MonitoringLock(engine, 777)
    assert again.acquired is True
    again.release()
