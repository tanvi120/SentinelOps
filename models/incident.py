
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    String,
    Text,
    DateTime,
    Index,
    Integer,
    ForeignKey,
)

from database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


class Incident(Base):
    __tablename__ = "incidents"

    incident_id = Column(
        String(50),
        primary_key=True,
        index=True
    )

    # Identifies the monitored application.
    # NULL is allowed for existing system-level incidents.
    app_id = Column(
        Integer,
        ForeignKey("monitored_apps.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    fingerprint = Column(
        String(64),
        nullable=True,
        index=True
    )

    title = Column(
        String(255),
        nullable=False
    )

    description = Column(
        Text,
        nullable=True
    )

    severity = Column(
        String(20),
        nullable=False
    )

    status = Column(
        String(30),
        nullable=False,
        default="OPEN"
    )

    first_seen = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now
    )

    last_seen = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now
    )

    resolved_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now
    )


Index(
    "ix_incidents_status_severity",
    Incident.status,
    Incident.severity
)
