from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Text,
    DateTime,
    ForeignKey,
)

from database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


class IncidentEvidence(Base):
    __tablename__ = "incident_evidence"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    incident_id = Column(
        String(50),
        ForeignKey("incidents.incident_id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    evidence_type = Column(
        String(50),
        nullable=False
    )

    evidence_data = Column(
        Text,
        nullable=True
    )

    cpu_usage = Column(
        Float,
        nullable=True
    )

    ram_usage = Column(
        Float,
        nullable=True
    )

    disk_usage = Column(
        Float,
        nullable=True
    )

    collected_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now
    )

    source = Column(
        String(100),
        nullable=True
    )