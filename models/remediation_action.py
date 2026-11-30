from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Boolean,
    DateTime,
    ForeignKey,
)

from database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


class RemediationAction(Base):
    __tablename__ = "remediation_actions"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    action_id = Column(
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

    root_cause = Column(
        Text,
        nullable=True
    )

    action_type = Column(
        String(100),
        nullable=False
    )

    description = Column(
        Text,
        nullable=False
    )

    expected_outcome = Column(
        Text,
        nullable=True
    )

    risk_level = Column(
        String(30),
        nullable=False,
        default="LOW"
    )

    prerequisites = Column(
        Text,
        nullable=True
    )

    rollback_instructions = Column(
        Text,
        nullable=True
    )

    requires_approval = Column(
        Boolean,
        nullable=False,
        default=True
    )

    status = Column(
        String(30),
        nullable=False,
        default="PROPOSED"
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now
    )