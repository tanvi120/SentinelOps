
import uuid
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from models.incident import Incident
from models.incident_history import IncidentHistory
from services.monitoring_state_service import (
    release_monitoring_state_for_incident
)

TERMINAL_STATUSES = ["RESOLVED", "FAILED"]


class ResolutionNotAllowed(ValueError):
    """Raised when something tries to resolve an incident without proof."""


ACTIVE_STATUSES = [
    "OPEN",
    "INVESTIGATING",
    "PENDING_APPROVAL",
    "REMEDIATING",
    "VERIFYING"
]


def create_incident(
    db: Session,
    title: str,
    description: str,
    severity: str,
    fingerprint: str = None,
    app_id: int = None
):
    """
    Create a new incident or reuse an existing active incident.

    PostgreSQL advisory locks prevent simultaneous workers
    from creating duplicate incidents for the same fingerprint.
    """

    try:

        if fingerprint:

            # PostgreSQL transaction-level concurrency protection.
            if db.get_bind().dialect.name == "postgresql":

                lock_key = (
                    f"sentinelops:incident:{app_id}:{fingerprint}"
                )

                db.execute(
                    text(
                        "SELECT pg_advisory_xact_lock(hashtext(:lock_key))"
                    ),
                    {"lock_key": lock_key}
                )

            existing_query = db.query(Incident).filter(
                Incident.fingerprint == fingerprint,
                Incident.status.in_(ACTIVE_STATUSES)
            )

            if app_id is None:
                existing_query = existing_query.filter(
                    Incident.app_id.is_(None)
                )
            else:
                existing_query = existing_query.filter(
                    Incident.app_id == app_id
                )

            existing_incident = (
                existing_query
                .order_by(Incident.last_seen.desc())
                .first()
            )

            if existing_incident:

                existing_incident.last_seen = datetime.now(timezone.utc)

                db.commit()
                db.refresh(existing_incident)

                print(
                    "Existing active incident detected:",
                    existing_incident.incident_id
                )

                return existing_incident

        incident_id = (
            f"INC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-"
            f"{uuid.uuid4().hex[:8].upper()}"
        )

        incident = Incident(
            incident_id=incident_id,
            app_id=app_id,
            fingerprint=fingerprint,
            title=title,
            description=description,
            severity=severity.upper(),
            status="OPEN"
        )

        history = IncidentHistory(
            incident_id=incident_id,
            previous_status=None,
            new_status="OPEN",
            event_type="INCIDENT_CREATED",
            description="New incident created in SentinelOps",
            performed_by="SYSTEM"
        )

        db.add(incident)
        db.add(history)

        db.commit()
        db.refresh(incident)

        return incident

    except Exception:
        db.rollback()
        raise


def get_all_incidents(db: Session):
    return (
        db.query(Incident)
        .order_by(Incident.created_at.desc())
        .all()
    )


def get_incident_by_id(db: Session, incident_id: str):
    return (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )


def update_incident_status(
    db: Session,
    incident_id: str,
    new_status: str,
    performed_by: str = "SYSTEM",
    allow_resolve: bool = False
):
    """
    Change an incident's status.

    RESOLVED is refused unless ``allow_resolve=True``. Only trusted server-side
    code that has itself verified recovery (the recovery verification service,
    the automatic health-check monitor, the host-metrics monitor) may pass it.
    The public API never does.
    """

    incident = get_incident_by_id(db, incident_id)

    if not incident:
        return None

    previous_status = incident.status
    new_status = new_status.upper()

    if new_status == "RESOLVED" and not allow_resolve:
        raise ResolutionNotAllowed(
            "An incident can only be resolved through verified recovery"
        )

    history = IncidentHistory(
        incident_id=incident_id,
        previous_status=previous_status,
        new_status=new_status,
        event_type="STATUS_UPDATED",
        description=(
            f"Incident status changed from "
            f"{previous_status} to {new_status}"
        ),
        performed_by=performed_by
    )

    incident.status = new_status

    # Record the time when the incident is resolved.
    if new_status == "RESOLVED":
        incident.resolved_at = datetime.now(timezone.utc)

    # A terminal incident must not keep suppressing future alerts.
    if new_status in TERMINAL_STATUSES:
        release_monitoring_state_for_incident(db, incident)

    try:
        db.add(history)
        db.commit()
        db.refresh(incident)

        return incident

    except Exception:
        db.rollback()
        raise
