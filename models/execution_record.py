
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    Index,
    text,
)

from database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


class ExecutionRecord(Base):
    __tablename__ = "execution_records"

    __table_args__ = (
        Index(
            "uq_execution_one_active_or_success_per_action",
            "action_id",
            unique=True,
            postgresql_where=text(
                "status IN ('RUNNING', 'SUCCESS')"
            ),
            sqlite_where=text(
                "status IN ('RUNNING', 'SUCCESS')"
            ),
        ),
    )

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
