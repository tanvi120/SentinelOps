from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
)

from database.connection import Base

def utc_now():
    return datetime.now(timezone.utc)

class ExecutionRecord(Base):
    __tablename__ = "execution_records"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    execution_id = Column(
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

    action_id = Column(
        String(50),
        ForeignKey("remediation_actions.action_id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    approval_id = Column(
        String(50),
        ForeignKey("approvals.approval_id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    status = Column(
        String(30),
        nullable=False,
        default="PENDING"
    )

    execution_output = Column(
        Text,
        nullable=True
    )

    error_details = Column(
        Text,
        nullable=True
    )

    started_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    completed_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now
    )