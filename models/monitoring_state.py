
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    String,
)

from database.connection import Base

def utc_now():
    return datetime.now(timezone.utc)

class MonitoringState(Base):
    __tablename__ = "monitoring_states"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    app_id = Column(
        Integer,
        ForeignKey("monitored_apps.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True
    )

    failure_count = Column(
        Integer,
        nullable=False,
        default=0
    )

    recovery_success_count = Column(
        Integer,
        nullable=False,
        default=0
    )

    alerted = Column(
        Boolean,
        nullable=False,
        default=False
    )

    active_incident_id = Column(
        String(50),
        ForeignKey("incidents.incident_id", ondelete="SET NULL"),
        nullable=True
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now
    )