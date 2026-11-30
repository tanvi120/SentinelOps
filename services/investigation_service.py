
import json

from sqlalchemy.orm import Session

from models.incident import Incident
from models.investigation import Investigation


def save_investigation(
    db: Session,
    incident_id: str,
    investigation_data: dict
):
    """Save AI Root Cause Analysis results in PostgreSQL."""

    incident = (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )

    if not incident:
        return None

    investigation = Investigation(
        incident_id=incident_id,
        summary=investigation_data.get("summary", "No summary available"),
        failure_category=investigation_data.get("failure_category"),
        probable_root_cause=investigation_data.get("probable_root_cause"),
        confirmed_evidence=json.dumps(
            investigation_data.get("confirmed_evidence", [])
        ),
        possible_causes=json.dumps(
            investigation_data.get("possible_causes", [])
        ),
        confidence=investigation_data.get("confidence"),
        recommendations=json.dumps(
            investigation_data.get("recommendations", [])
        ),
        missing_information=json.dumps(
            investigation_data.get("missing_information", [])
        ),
        status=investigation_data.get("status", "COMPLETED")
    )

    try:
        db.add(investigation)
        db.commit()
        db.refresh(investigation)

        return investigation

    except Exception:
        db.rollback()
        raise


def get_incident_investigations(db: Session, incident_id: str):
    """Retrieve all AI investigations for an incident."""

    return (
        db.query(Investigation)
        .filter(Investigation.incident_id == incident_id)
        .order_by(Investigation.created_at.desc())
        .all()
    )
