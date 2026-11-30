
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
import json

from database.connection import get_db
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
    incident_id: str
    incident: str
    evidence: str


@router.post("/investigate")
def investigate(
    request: RCARequest,
    db: Session = Depends(get_db)
):
    result = investigate_incident(
        incident=request.incident,
        evidence=request.evidence,
        incident_id=request.incident_id
    )

    if result.get("status") != "success":
        raise HTTPException(status_code=500, detail=result)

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
