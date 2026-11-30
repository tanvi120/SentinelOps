
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from models.incident import Incident
from models.remediation_action import RemediationAction
from models.approval import Approval


def create_approval_request(
    db: Session,
    incident_id: str,
    action_id: str,
    requested_by: str = "ADMIN"
):
    """Create a human approval request for a remediation action."""

    incident = (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )

    if not incident:
        return None, "Incident not found"

    action = (
        db.query(RemediationAction)
        .filter(
            RemediationAction.action_id == action_id,
            RemediationAction.incident_id == incident_id
        )
        .first()
    )

    if not action:
        return None, "Remediation action not found"

    if not action.requires_approval:
        return None, "This action does not require approval"

    if action.status != "PROPOSED":
        return None, "Action is not available for approval"

    existing_approval = (
        db.query(Approval)
        .filter(
            Approval.action_id == action_id,
            Approval.status == "PENDING"
        )
        .first()
    )

    if existing_approval:
        return existing_approval, "Pending approval already exists"

    approval = Approval(
        approval_id=f"APR-{uuid.uuid4().hex[:8].upper()}",
        incident_id=incident_id,
        action_id=action_id,
        status="PENDING",
        requested_by=requested_by
    )

    try:
        db.add(approval)
        db.commit()
        db.refresh(approval)

        return approval, "Approval request created successfully"

    except Exception:
        db.rollback()
        raise


def get_approval_by_id(db: Session, approval_id: str):
    """Retrieve an approval request."""

    return (
        db.query(Approval)
        .filter(Approval.approval_id == approval_id)
        .first()
    )


def decide_approval(
    db: Session,
    approval_id: str,
    decision: str,
    decided_by: str,
    comments: str = None
):
    """Approve or reject a pending approval request."""

    approval = get_approval_by_id(db, approval_id)

    if not approval:
        return None, "Approval request not found"

    if approval.status != "PENDING":
        return None, "Approval has already been decided"

    action = (
        db.query(RemediationAction)
        .filter(
            RemediationAction.action_id == approval.action_id
        )
        .first()
    )

    if not action:
        return None, "Remediation action not found"

    decision = decision.upper()

    if decision not in ["APPROVED", "REJECTED"]:
        return None, "Invalid approval decision"

    try:
        approval.status = decision
        approval.decided_by = decided_by
        approval.comments = comments
        approval.decided_at = datetime.now(timezone.utc)

        if decision == "APPROVED":
            action.status = "APPROVED"
        else:
            action.status = "REJECTED"

        db.commit()
        db.refresh(approval)

        return approval, "Approval decision saved successfully"

    except Exception:
        db.rollback()
        raise
