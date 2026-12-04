
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database.connection import get_db
from core.security import (
    AuthenticatedUser,
    require_operator,
    require_viewer
)

from services.incident_service import (
    create_incident,
    get_all_incidents,
    get_incident_by_id,
    update_incident_status,
)

from services.history_service import get_incident_history

from services.evidence_service import (
    save_incident_evidence,
    get_incident_evidence
)


router = APIRouter(
    prefix="/api/incidents",
    tags=["Incidents"]
)


class IncidentCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    severity: str = Field(pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    fingerprint: str | None = None


class IncidentStatusUpdateRequest(BaseModel):
    status: str = Field(
        pattern="^(OPEN|INVESTIGATING|PENDING_APPROVAL|REMEDIATING|VERIFYING|RESOLVED|FAILED)$"
    )


class EvidenceCreateRequest(BaseModel):
    evidence_type: str
    evidence_data: str | None = None
    cpu_usage: float | None = Field(default=None, ge=0, le=100)
    ram_usage: float | None = Field(default=None, ge=0, le=100)
    disk_usage: float | None = Field(default=None, ge=0, le=100)
    source: str = "SentinelOps"


@router.post("/")
def create_new_incident(
    request: IncidentCreateRequest,
    current_user: AuthenticatedUser = Depends(require_operator),
    db: Session = Depends(get_db)
):
    try:
        incident = create_incident(
            db=db,
            title=request.title,
            description=request.description,
            severity=request.severity,
            fingerprint=request.fingerprint
        )

        return {
            "status": "success",
            "message": "Incident saved successfully",
            "incident": {
                "incident_id": incident.incident_id,
                "title": incident.title,
                "severity": incident.severity,
                "status": incident.status
            }
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to save incident"
        )


@router.get("/")
def get_incidents(
    current_user: AuthenticatedUser = Depends(require_viewer),
    db: Session = Depends(get_db)
):
    incidents = get_all_incidents(db)

    return {
        "status": "success",
        "total_incidents": len(incidents),
        "incidents": [
            {
                "incident_id": incident.incident_id,
                "title": incident.title,
                "description": incident.description,
                "severity": incident.severity,
                "status": incident.status,
                "created_at": incident.created_at
            }
            for incident in incidents
        ]
    }


@router.get("/{incident_id}")
def get_incident(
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

    return {
        "status": "success",
        "incident": {
            "incident_id": incident.incident_id,
            "title": incident.title,
            "description": incident.description,
            "severity": incident.severity,
            "status": incident.status,
            "created_at": incident.created_at
        }
    }


@router.patch("/{incident_id}/status")
def change_incident_status(
    incident_id: str,
    request: IncidentStatusUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_operator),
    db: Session = Depends(get_db)
):
    try:
        existing_incident = get_incident_by_id(db, incident_id)

        if not existing_incident:
            raise HTTPException(
                status_code=404,
                detail="Incident not found"
            )

        if request.status == "RESOLVED":
            raise HTTPException(
                status_code=409,
                detail=(
                    "Incidents cannot be resolved directly. Run recovery "
                    "verification (POST /api/recovery/verify) instead."
                )
            )

        previous_status = existing_incident.status

        incident = update_incident_status(
            db=db,
            incident_id=incident_id,
            new_status=request.status,
            performed_by=current_user.username
        )

        return {
            "status": "success",
            "message": "Incident status updated successfully",
            "incident": {
                "incident_id": incident.incident_id,
                "previous_status": previous_status,
                "new_status": incident.status
            }
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to update incident status"
        )


@router.get("/{incident_id}/history")
def get_history(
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

    history = get_incident_history(db, incident_id)

    return {
        "status": "success",
        "incident_id": incident_id,
        "total_events": len(history),
        "history": [
            {
                "previous_status": event.previous_status,
                "new_status": event.new_status,
                "event_type": event.event_type,
                "description": event.description,
                "performed_by": event.performed_by,
                "created_at": event.created_at
            }
            for event in history
        ]
    }


@router.post("/{incident_id}/evidence")
def create_evidence(
    incident_id: str,
    request: EvidenceCreateRequest,
    current_user: AuthenticatedUser = Depends(require_operator),
    db: Session = Depends(get_db)
):
    try:
        evidence = save_incident_evidence(
            db=db,
            incident_id=incident_id,
            evidence_type=request.evidence_type,
            evidence_data=request.evidence_data,
            cpu_usage=request.cpu_usage,
            ram_usage=request.ram_usage,
            disk_usage=request.disk_usage,
            source=request.source
        )

        if not evidence:
            raise HTTPException(
                status_code=404,
                detail="Incident not found"
            )

        return {
            "status": "success",
            "message": "Incident evidence saved successfully",
            "evidence": {
                "id": evidence.id,
                "incident_id": evidence.incident_id,
                "evidence_type": evidence.evidence_type,
                "cpu_usage": evidence.cpu_usage,
                "ram_usage": evidence.ram_usage,
                "disk_usage": evidence.disk_usage,
                "source": evidence.source,
                "collected_at": evidence.collected_at
            }
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to save incident evidence"
        )


@router.get("/{incident_id}/evidence")
def get_evidence(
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

    evidence_list = get_incident_evidence(db, incident_id)

    return {
        "status": "success",
        "incident_id": incident_id,
        "total_evidence": len(evidence_list),
        "evidence": [
            {
                "id": evidence.id,
                "evidence_type": evidence.evidence_type,
                "evidence_data": evidence.evidence_data,
                "cpu_usage": evidence.cpu_usage,
                "ram_usage": evidence.ram_usage,
                "disk_usage": evidence.disk_usage,
                "source": evidence.source,
                "collected_at": evidence.collected_at
            }
            for evidence in evidence_list
        ]
    }
