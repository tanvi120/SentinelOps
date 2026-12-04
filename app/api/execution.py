
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
import json

from database.connection import get_db
from core.security import AuthenticatedUser, require_admin, require_viewer

from models.execution_record import ExecutionRecord

from services.execution_service import execute_approved_action


router = APIRouter(
    prefix="/api/execution",
    tags=["Safe Execution"]
)


class ExecutionRequest(BaseModel):
    approval_id: str = Field(min_length=1, max_length=100)


@router.post("/execute")
def execute_action(
    request: ExecutionRequest,
    current_user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db)
):
    try:
        execution, message = execute_approved_action(
            db=db,
            approval_id=request.approval_id
        )

        if not execution:
            raise HTTPException(
                status_code=400,
                detail=message
            )

        return {
            "status": "success",
            "message": message,
            "execution": {
                "execution_id": execution.execution_id,
                "incident_id": execution.incident_id,
                "action_id": execution.action_id,
                "approval_id": execution.approval_id,
                "status": execution.status,
                "execution_output": (
                    json.loads(execution.execution_output)
                    if execution.execution_output
                    else None
                ),
                "started_at": execution.started_at,
                "completed_at": execution.completed_at
            }
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to execute remediation action"
        )


@router.get("/{execution_id}")
def get_execution(
    execution_id: str,
    current_user: AuthenticatedUser = Depends(require_viewer),
    db: Session = Depends(get_db)
):
    execution = (
        db.query(ExecutionRecord)
        .filter(
            ExecutionRecord.execution_id == execution_id
        )
        .first()
    )

    if not execution:
        raise HTTPException(
            status_code=404,
            detail="Execution record not found"
        )

    return {
        "status": "success",
        "execution": {
            "execution_id": execution.execution_id,
            "incident_id": execution.incident_id,
            "action_id": execution.action_id,
            "approval_id": execution.approval_id,
            "status": execution.status,
            "execution_output": (
                json.loads(execution.execution_output)
                if execution.execution_output
                else None
            ),
            "error_details": execution.error_details,
            "started_at": execution.started_at,
            "completed_at": execution.completed_at
        }
    }
