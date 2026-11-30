
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from models.incident import Incident
from models.incident_history import IncidentHistory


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
    fingerprint: str = None
):
    """
    Create a new incident or reuse an existing active incident
    with the same fingerprint.
    """

    # Check whether an active incident already exists
    if fingerprint:

        existing_incident = (
            db.query(Incident)
            .filter(
                Incident.fingerprint == fingerprint,
                Incident.status.in_(ACTIVE_STATUSES)
            )
            .order_by(Incident.last_seen.desc())
            .first()
        )

        if existing_incident:

            existing_incident.last_seen = datetime.now(timezone.utc)

            try:
                db.commit()
                db.refresh(existing_incident)

                print(
                    "Existing active incident detected:",
                    existing_incident.incident_id
                )

                return existing_incident

            except Exception:
                db.rollback()
                raise

    # Create a new incident if no active match exists
    incident_id = (
        f"INC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-"
        f"{uuid.uuid4().hex[:8].upper()}"
    )

    incident = Incident(
        incident_id=incident_id,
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

    try:
        db.add(incident)
        db.add(history)

        db.commit()
        db.refresh(incident)

        return incident

    except Exception:
        db.rollback()
        raise


def get_all_incidents(db: Session):
    """Retrieve all incidents."""

    return (
        db.query(Incident)
        .order_by(Incident.created_at.desc())
        .all()
    )


def get_incident_by_id(db: Session, incident_id: str):
    """Retrieve one incident using its ID."""

    return (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )


def update_incident_status(
    db: Session,
    incident_id: str,
    new_status: str,
    performed_by: str = "SYSTEM"
):
    """Update incident status and record its history."""

    incident = get_incident_by_id(db, incident_id)

    if not incident:
        return None

    previous_status = incident.status
    new_status = new_status.upper()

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

    if new_status == "RESOLVED":
        incident.resolved_at = datetime.now(timezone.utc)

    try:
        db.add(history)
        db.commit()
        db.refresh(incident)

        return incident

    except Exception:
        db.rollback()
        raise
