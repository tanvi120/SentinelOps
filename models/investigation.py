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


class Investigation(Base):
    __tablename__ = "investigations"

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

    summary = Column(
        Text,
        nullable=False
    )

    failure_category = Column(
        String(100),
        nullable=True
    )

    probable_root_cause = Column(
        Text,
        nullable=True
    )

    confirmed_evidence = Column(
        Text,
        nullable=True
    )

    possible_causes = Column(
        Text,
        nullable=True
    )

    confidence = Column(
        Float,
        nullable=True
    )

    recommendations = Column(
        Text,
        nullable=True
    )

    missing_information = Column(
        Text,
        nullable=True
    )

    status = Column(
        String(30),
        nullable=False,
        default="COMPLETED"
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now
    )