
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database.connection import get_db

from services.approval_service import (
    create_approval_request,
    get_approval_by_id,
    decide_approval
)


router = APIRouter(
    prefix="/api/approvals",
    tags=["Human Approvals"]
)


class ApprovalRequest(BaseModel):
    incident_id: str
    action_id: str
    requested_by: str = "ADMIN"


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(
        pattern="^(APPROVED|REJECTED)$"
    )
    decided_by: str = "ADMIN"
    comments: str | None = None


@router.post("/request")
def request_approval(
    request: ApprovalRequest,
    db: Session = Depends(get_db)
):
    try:
        approval, message = create_approval_request(
            db=db,
            incident_id=request.incident_id,
            action_id=request.action_id,
            requested_by=request.requested_by
        )

        if not approval:
            raise HTTPException(
                status_code=400,
                detail=message
            )

        return {
            "status": "success",
            "message": message,
            "approval": {
                "approval_id": approval.approval_id,
                "incident_id": approval.incident_id,
                "action_id": approval.action_id,
                "status": approval.status,
                "requested_by": approval.requested_by,
                "requested_at": approval.requested_at
            }
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to create approval request"
        )


@router.get("/{approval_id}")
def get_approval(
    approval_id: str,
    db: Session = Depends(get_db)
):
    approval = get_approval_by_id(db, approval_id)

    if not approval:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found"
        )

    return {
        "status": "success",
        "approval": {
            "approval_id": approval.approval_id,
            "incident_id": approval.incident_id,
            "action_id": approval.action_id,
            "status": approval.status,
            "requested_by": approval.requested_by,
            "decided_by": approval.decided_by,
            "comments": approval.comments,
            "requested_at": approval.requested_at,
            "decided_at": approval.decided_at
        }
    }


@router.post("/{approval_id}/approve")
def approve_request(
    approval_id: str,
    request: ApprovalDecisionRequest,
    db: Session = Depends(get_db)
):
    if request.decision != "APPROVED":
        raise HTTPException(
            status_code=400,
            detail="Decision must be APPROVED"
        )

    return process_decision(
        db,
        approval_id,
        request
    )


@router.post("/{approval_id}/reject")
def reject_request(
    approval_id: str,
    request: ApprovalDecisionRequest,
    db: Session = Depends(get_db)
):
    if request.decision != "REJECTED":
        raise HTTPException(
            status_code=400,
            detail="Decision must be REJECTED"
        )

    return process_decision(
        db,
        approval_id,
        request
    )


def process_decision(db, approval_id, request):

    try:
        approval, message = decide_approval(
            db=db,
            approval_id=approval_id,
            decision=request.decision,
            decided_by=request.decided_by,
            comments=request.comments
        )

        if not approval:
            raise HTTPException(
                status_code=400,
                detail=message
            )

        return {
            "status": "success",
            "message": message,
            "approval": {
                "approval_id": approval.approval_id,
                "incident_id": approval.incident_id,
                "action_id": approval.action_id,
                "status": approval.status,
                "decided_by": approval.decided_by,
                "comments": approval.comments,
                "decided_at": approval.decided_at
            }
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to process approval decision"
        )
