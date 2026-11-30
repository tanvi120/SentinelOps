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


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    approval_id = Column(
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

    status = Column(
        String(30),
        nullable=False,
        default="PENDING"
    )

    requested_by = Column(
        String(100),
        nullable=True
    )

    decided_by = Column(
        String(100),
        nullable=True
    )

    comments = Column(
        Text,
        nullable=True
    )

    requested_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now
    )

    decided_at = Column(
        DateTime(timezone=True),
        nullable=True
    )