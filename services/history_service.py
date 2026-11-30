
from sqlalchemy.orm import Session

from models.incident_history import IncidentHistory


def get_incident_history(db: Session, incident_id: str):
    """Retrieve the complete history of an incident."""

    return (
        db.query(IncidentHistory)
        .filter(IncidentHistory.incident_id == incident_id)
        .order_by(IncidentHistory.created_at.asc())
        .all()
    )
