from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Float,
    DateTime,
    ForeignKey,
)

from database.connection import Base

def utc_now():
    return datetime.now(timezone.utc)

class RecoveryRecord(Base):
    __tablename__ = "recovery_records"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    recovery_id = Column(
        String(50),
        unique=True,
        nullable=False,
        index=True
    )

    incident_id = Column(
        String(50),
        ForeignKey("incidents.incident_id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    execution_id = Column(
        String(50),
        ForeignKey("execution_records.execution_id", ondelete="RESTRICT"),
        nullable=True,
        index=True
    )

    status = Column(
        String(30),
        nullable=False,
        default="PENDING"
    )

    before_cpu_usage = Column(Float, nullable=True)
    after_cpu_usage = Column(Float, nullable=True)

    before_ram_usage = Column(Float, nullable=True)
    after_ram_usage = Column(Float, nullable=True)

    before_disk_usage = Column(Float, nullable=True)
    after_disk_usage = Column(Float, nullable=True)

    application_healthy = Column(
        String(20),
        nullable=True
    )

    verification_details = Column(
        Text,
        nullable=True
    )

    verified_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now
    )