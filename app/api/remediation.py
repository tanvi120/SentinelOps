
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database.connection import get_db
from services.remediation_service import (
    create_remediation_action,
    get_incident_remediation_actions
)


router = APIRouter(
    prefix="/api/remediation",
    tags=["Remediation"]
)


class RemediationRequest(BaseModel):
    incident_id: str
    root_cause: str
    action_type: str
    description: str
    expected_outcome: str
    risk_level: str = Field(
        pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$"
    )
    prerequisites: str
    rollback_instructions: str
    requires_approval: bool = True


@router.post("/create")
def create_action(
    request: RemediationRequest,
    db: Session = Depends(get_db)
):
    try:
        action = create_remediation_action(
            db=db,
            incident_id=request.incident_id,
            root_cause=request.root_cause,
            action_type=request.action_type,
            description=request.description,
            expected_outcome=request.expected_outcome,
            risk_level=request.risk_level,
            prerequisites=request.prerequisites,
            rollback_instructions=request.rollback_instructions,
            requires_approval=request.requires_approval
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
