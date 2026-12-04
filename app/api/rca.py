
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
import json

from database.connection import get_db
from core.security import AuthenticatedUser, require_operator, require_viewer

from services.rca_service import investigate_incident
from services.investigation_service import (
    save_investigation,
    get_incident_investigations
)
from services.incident_service import get_incident_by_id


router = APIRouter(
    prefix="/api/rca",
    tags=["Root Cause Analysis"]
)


class RCARequest(BaseModel):
    incident_id: str = Field(min_length=1, max_length=100)
    incident: str = Field(min_length=1, max_length=10000)
    evidence: str = Field(min_length=1, max_length=50000)


@router.post("/investigate")
def investigate(
    request: RCARequest,
    current_user: AuthenticatedUser = Depends(require_operator),
    db: Session = Depends(get_db)
):
    incident_record = get_incident_by_id(db, request.incident_id)

    if not incident_record:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    result = investigate_incident(
        incident=request.incident,
        evidence=request.evidence,
        incident_id=request.incident_id
    )

    if result.get("status") != "success":
        raise HTTPException(
            status_code=502,
            detail="AI investigation could not be completed"
        )

    try:
        saved_investigation = save_investigation(
            db=db,
            incident_id=request.incident_id,
            investigation_data=result["data"]
        )

        if not saved_investigation:
            raise HTTPException(
                status_code=404,
                detail="Incident not found in database"
            )

        return {
            "status": "success",
            "message": "AI investigation completed and saved successfully",
            "incident_id": request.incident_id,
            "investigation_id": saved_investigation.id,
            "data": result["data"]
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to save investigation in PostgreSQL"
        )


@router.get("/{incident_id}")
def retrieve_investigations(
    incident_id: str,
    current_user: AuthenticatedUser = Depends(require_viewer),
    db: Session = Depends(get_db)
):
    incident = get_incident_by_id(db, incident_id)

    if not incident:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    investigations = get_incident_investigations(db, incident_id)

    return {
        "status": "success",
        "incident_id": incident_id,
        "total_investigations": len(investigations),
        "investigations": [
            {
                "investigation_id": item.id,
                "summary": item.summary,
                "failure_category": item.failure_category,
                "probable_root_cause": item.probable_root_cause,
                "confirmed_evidence": json.loads(item.confirmed_evidence or "[]"),
                "possible_causes": json.loads(item.possible_causes or "[]"),
                "confidence": item.confidence,
                "recommendations": json.loads(item.recommendations or "[]"),
                "missing_information": json.loads(item.missing_information or "[]"),
                "status": item.status,
                "created_at": item.created_at
            }
            for item in investigations
        ]
    }
