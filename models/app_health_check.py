
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Text,
    DateTime,
    ForeignKey,
    Index,
)

from database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


class AppHealthCheck(Base):
    __tablename__ = "app_health_checks"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    app_id = Column(
        Integer,
        ForeignKey("monitored_apps.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    status = Column(
        String(20),
        nullable=False
    )

    http_status_code = Column(
        Integer,
        nullable=True
    )

    response_time_ms = Column(
        Float,
        nullable=True
    )

    error = Column(
        Text,
        nullable=True
    )

    checked_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now
    )


Index(
    "ix_app_health_checks_app_checked",
    AppHealthCheck.app_id,
    AppHealthCheck.checked_at
)
