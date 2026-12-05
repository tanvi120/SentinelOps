
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database.connection import get_db
from core.security import AuthenticatedUser, require_operator, require_viewer
from services.execution_service import (
    RemediationRefused,
    resolve_demo_reset_target
)

from services.remediation_service import (
    create_remediation_action,
    get_incident_remediation_actions
)


router = APIRouter(
    prefix="/api/remediation",
    tags=["Remediation"]
)


class RemediationRequest(BaseModel):
    incident_id: str = Field(min_length=1, max_length=100)
    # Only allow-listed, non-shell action types are accepted (enforced again at execution).
    action_type: Literal["MEMORY_DIAGNOSTICS", "RESET_DEMO_APP"] = "MEMORY_DIAGNOSTICS"
    root_cause: str = Field(min_length=1, max_length=5000)
    description: str = Field(min_length=1, max_length=5000)
    expected_outcome: str = Field(min_length=1, max_length=2000)
    prerequisites: str = Field(min_length=1, max_length=2000)
    rollback_instructions: str = Field(min_length=1, max_length=2000)


@router.post("/create")
def create_action(
    request: RemediationRequest,
    current_user: AuthenticatedUser = Depends(require_operator),
    db: Session = Depends(get_db)
):
    if request.action_type == "RESET_DEMO_APP":
        # Refuse early unless the incident's app is on the demo allowlist.
        try:
            resolve_demo_reset_target(db, request.incident_id)
        except RemediationRefused as refusal:
            raise HTTPException(status_code=400, detail=str(refusal))

    try:
        action = create_remediation_action(
            db=db,
            incident_id=request.incident_id,
            root_cause=request.root_cause,
            action_type=request.action_type,
            description=request.description,
            expected_outcome=request.expected_outcome,
            risk_level="MEDIUM" if request.action_type == "RESET_DEMO_APP" else "LOW",
            prerequisites=request.prerequisites,
            rollback_instructions=request.rollback_instructions,
            requires_approval=True
        )

        if not action:
            raise HTTPException(
                status_code=404,
                detail="Incident not found"
            )

        return {
            "status": "success",
            "message": "Remediation action saved successfully",
            "action": {
                "action_id": action.action_id,
                "incident_id": action.incident_id,
                "action_type": action.action_type,
                "description": action.description,
                "risk_level": action.risk_level,
                "requires_approval": action.requires_approval,
                "status": action.status
            }
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to create remediation action"
        )


@router.get("/{incident_id}")
def get_remediation_actions(
    incident_id: str,
    current_user: AuthenticatedUser = Depends(require_viewer),
    db: Session = Depends(get_db)
):
    actions = get_incident_remediation_actions(
        db=db,
        incident_id=incident_id
    )

    return {
        "status": "success",
        "incident_id": incident_id,
        "total_actions": len(actions),
        "actions": [
            {
                "action_id": action.action_id,
                "action_type": action.action_type,
                "description": action.description,
                "expected_outcome": action.expected_outcome,
                "risk_level": action.risk_level,
                "prerequisites": action.prerequisites,
                "rollback_instructions": action.rollback_instructions,
                "requires_approval": action.requires_approval,
                "status": action.status,
                "created_at": action.created_at
            }
            for action in actions
        ]
    }
