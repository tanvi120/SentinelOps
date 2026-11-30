
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database.connection import get_db
from models.recovery_record import RecoveryRecord
from services.recovery_service import verify_incident_recovery


router = APIRouter(
    prefix="/api/recovery",
    tags=["Recovery Verification"]
)


class RecoveryRequest(BaseModel):
    incident_id: str
    execution_id: str

    before_metrics: dict
    after_metrics: dict

    application_healthy: bool

    ram_threshold: float = Field(default=85.0, gt=0, le=100)
    cpu_threshold: float = Field(default=85.0, gt=0, le=100)
    disk_threshold: float = Field(default=90.0, gt=0, le=100)


@router.post("/verify")
def verify_recovery(
    request: RecoveryRequest,
    db: Session = Depends(get_db)
):
    try:
        recovery, message = verify_incident_recovery(
            db=db,
            incident_id=request.incident_id,
            execution_id=request.execution_id,
            before_metrics=request.before_metrics,
            after_metrics=request.after_metrics,
            application_healthy=request.application_healthy,
            ram_threshold=request.ram_threshold,
            cpu_threshold=request.cpu_threshold,
            disk_threshold=request.disk_threshold
        )

        if not recovery:
            raise HTTPException(status_code=400, detail=message)

        return {
            "status": "success",
            "message": message,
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


@router.get("/{incident_id}")
def get_recovery_history(
    incident_id: str,
    db: Session = Depends(get_db)
):
    recoveries = (
        db.query(RecoveryRecord)
        .filter(RecoveryRecord.incident_id == incident_id)
        .order_by(RecoveryRecord.created_at.desc())
        .all()
    )

    if not recoveries:
        raise HTTPException(
            status_code=404,
            detail="No recovery records found for this incident"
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
