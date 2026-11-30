
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    Float,
    DateTime,
)

from database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


class MonitoredApp(Base):
    __tablename__ = "monitored_apps"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    name = Column(
        String(150),
        nullable=False
    )

    health_url = Column(
        String(500),
        nullable=False
    )

    environment = Column(
        String(50),
        nullable=False,
        default="development"
    )

    interval_seconds = Column(
        Integer,
        nullable=False,
        default=10
    )

    failure_threshold = Column(
        Integer,
        nullable=False,
        default=3
    )

    timeout_seconds = Column(
        Float,
        nullable=False,
        default=5.0
    )

    enabled = Column(
        Boolean,
        nullable=False,
        default=True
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
