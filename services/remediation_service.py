
import uuid

from sqlalchemy.orm import Session

from models.incident import Incident
from models.remediation_action import RemediationAction


def create_remediation_action(
    db: Session,
    incident_id: str,
    root_cause: str,
    action_type: str,
    description: str,
    expected_outcome: str,
    risk_level: str,
    prerequisites: str,
    rollback_instructions: str,
    requires_approval: bool = True
):
    """Create and save a remediation action."""

    incident = (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )

    if not incident:
        return None

    action = RemediationAction(
        action_id=f"ACT-{uuid.uuid4().hex[:8].upper()}",
        incident_id=incident_id,
        root_cause=root_cause,
        action_type=action_type,
        description=description,
        expected_outcome=expected_outcome,
        risk_level=risk_level.upper(),
        prerequisites=prerequisites,
        rollback_instructions=rollback_instructions,
        requires_approval=requires_approval,
        status="PROPOSED"
    )

    try:
        db.add(action)
        db.commit()
        db.refresh(action)

        return action

    except Exception:
        db.rollback()
        raise


def get_incident_remediation_actions(
    db: Session,
    incident_id: str
):
    """Retrieve remediation actions for an incident."""

    return (
        db.query(RemediationAction)
        .filter(RemediationAction.incident_id == incident_id)
        .order_by(RemediationAction.created_at.desc())
        .all()
    )
