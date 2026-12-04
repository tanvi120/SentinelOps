
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from database.connection import get_db
from core.security import AuthenticatedUser, require_operator, require_viewer

from app.monitoring.health_checker import check_application_health
from models.incident import Incident
from models.monitored_app import MonitoredApp
from models.recovery_record import RecoveryRecord
from services.recovery_service import (
    collect_server_metrics,
    verify_incident_recovery
)


router = APIRouter(
    prefix="/api/recovery",
    tags=["Recovery Verification"]
)


# Recovery thresholds are controlled by the backend.
# Clients cannot override these values.
RAM_THRESHOLD = 85.0
CPU_THRESHOLD = 85.0
DISK_THRESHOLD = 90.0


class RecoveryRequest(BaseModel):
    """
    Request to verify recovery.

    Only the incident and execution identifiers are used. Recovery is decided
    from a FRESH health check and FRESH telemetry taken by the server. Any
    ``manual_observation`` text is stored for the audit trail, labelled as
    manual, and is never used as proof.
    """

    incident_id: str = Field(min_length=1, max_length=100)
    execution_id: str = Field(min_length=1, max_length=100)

    manual_observation: str | None = Field(default=None, max_length=1000)


@router.post("/verify")
async def verify_recovery(
    request: RecoveryRequest,
    current_user: AuthenticatedUser = Depends(require_operator),
    db: Session = Depends(get_db)
):
    try:
        incident = (
            db.query(Incident)
            .filter(Incident.incident_id == request.incident_id)
            .first()
        )

        if not incident:
            raise HTTPException(status_code=400, detail="Incident not found")

        # Fresh server-side evidence. Nothing here comes from the client.
        server_metrics = await run_in_threadpool(collect_server_metrics)

        server_health = None

        if incident.app_id is not None:
            monitored_app = (
                db.query(MonitoredApp)
                .filter(MonitoredApp.id == incident.app_id)
                .first()
            )

            if monitored_app:
                server_health = await check_application_health(
                    monitored_app.health_url,
                    monitored_app.timeout_seconds
                )

        recovery, message = await run_in_threadpool(
            verify_incident_recovery,
            db=db,
            incident_id=request.incident_id,
            execution_id=request.execution_id,
            server_metrics=server_metrics,
            server_health=server_health,
            manual_observation=request.manual_observation,
            ram_threshold=RAM_THRESHOLD,
            cpu_threshold=CPU_THRESHOLD,
            disk_threshold=DISK_THRESHOLD
        )

        if not recovery:
            raise HTTPException(
                status_code=400,
                detail=message
            )

        return {
            "status": "success",
            "message": message,
            "verification_source": "SERVER_FRESH_CHECK",
            "recovery": {
                "recovery_id": recovery.recovery_id,
                "incident_id": recovery.incident_id,
                "execution_id": recovery.execution_id,
                "status": recovery.status,
                "verification_details": recovery.verification_details,
                "application_healthy": recovery.application_healthy,
                "verified_at": recovery.verified_at
            }
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to verify incident recovery"
        )


@router.get(
    "/{incident_id}",
    summary="List recovery verification records for an incident",
    responses={
        200: {
            "description": (
                "Recovery records, newest first. An existing incident that has "
                "no recovery record yet returns an empty list "
                "(total_recovery_attempts = 0), not an error."
            )
        },
        404: {"description": "The incident does not exist."}
    }
)
def get_recovery_history(
    incident_id: str,
    current_user: AuthenticatedUser = Depends(require_viewer),
    db: Session = Depends(get_db)
):
    incident = (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )

    if not incident:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    recoveries = (
        db.query(RecoveryRecord)
        .filter(
            RecoveryRecord.incident_id == incident_id
        )
        .order_by(
            RecoveryRecord.created_at.desc()
        )
        .all()
    )

    return {
        "status": "success",
        "incident_id": incident_id,
        "total_recovery_attempts": len(recoveries),
        "recoveries": [
            {
                "recovery_id": item.recovery_id,
                "execution_id": item.execution_id,
                "status": item.status,
                "before_cpu_usage": item.before_cpu_usage,
                "after_cpu_usage": item.after_cpu_usage,
                "before_ram_usage": item.before_ram_usage,
                "after_ram_usage": item.after_ram_usage,
                "before_disk_usage": item.before_disk_usage,
                "after_disk_usage": item.after_disk_usage,
                "application_healthy": item.application_healthy,
                "verification_details": item.verification_details,
                "verified_at": item.verified_at
            }
            for item in recoveries
        ]
    }
