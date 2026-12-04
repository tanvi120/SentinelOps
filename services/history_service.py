
from sqlalchemy.orm import Session

from models.incident import Incident
from models.incident_history import IncidentHistory


def get_incident_history(db: Session, incident_id: str):
    """Retrieve the complete history of an incident."""

    return (
        db.query(IncidentHistory)
        .filter(IncidentHistory.incident_id == incident_id)
        .order_by(IncidentHistory.created_at.asc())
        .all()
    )


def add_audit_event(
    db: Session,
    incident_id: str,
    event_type: str,
    description: str,
    performed_by: str
):
    """
    Stage an audit entry on the incident timeline WITHOUT committing, so it is
    saved atomically with the state change it describes. The incident's own
    status is not modified (previous_status == new_status).
    """

    incident = (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )

    status = incident.status if incident else None

    db.add(
        IncidentHistory(
            incident_id=incident_id,
            previous_status=status,
            new_status=status,
            event_type=event_type,
            description=description[:1000],
            performed_by=performed_by
        )
    )
