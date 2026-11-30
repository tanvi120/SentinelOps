
from sqlalchemy.orm import Session

from models.incident_evidence import IncidentEvidence
from models.incident import Incident


def save_incident_evidence(
    db: Session,
    incident_id: str,
    evidence_type: str,
    evidence_data: str = None,
    cpu_usage: float = None,
    ram_usage: float = None,
    disk_usage: float = None,
    source: str = "SentinelOps"
):
    """Save system evidence linked to an incident."""

    incident = (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )

    if not incident:
        return None

    evidence = IncidentEvidence(
        incident_id=incident_id,
        evidence_type=evidence_type,
        evidence_data=evidence_data,
        cpu_usage=cpu_usage,
        ram_usage=ram_usage,
        disk_usage=disk_usage,
        source=source
    )

    try:
        db.add(evidence)
        db.commit()
        db.refresh(evidence)

        return evidence

    except Exception:
        db.rollback()
        raise


def get_incident_evidence(db: Session, incident_id: str):
    """Retrieve all evidence linked to an incident."""

    return (
        db.query(IncidentEvidence)
        .filter(IncidentEvidence.incident_id == incident_id)
        .order_by(IncidentEvidence.collected_at.asc())
        .all()
    )
