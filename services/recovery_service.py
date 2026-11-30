
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from models.incident import Incident
from models.execution_record import ExecutionRecord
from models.recovery_record import RecoveryRecord


def verify_incident_recovery(
    db: Session,
    incident_id: str,
    execution_id: str,
    before_metrics: dict,
    after_metrics: dict,
    application_healthy: bool,
    ram_threshold: float = 85.0,
    cpu_threshold: float = 85.0,
    disk_threshold: float = 90.0
):
    """
    Verify recovery using system metrics and application health.
    """

    incident = (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )

    if not incident:
        return None, "Incident not found"

    execution = (
        db.query(ExecutionRecord)
        .filter(
            ExecutionRecord.execution_id == execution_id,
            ExecutionRecord.incident_id == incident_id
        )
        .first()
    )

    if not execution:
        return None, "Execution record not found"

    if execution.status != "SUCCESS":
        return None, "Execution was not successful"

    required_metrics = ["cpu_usage", "ram_usage", "disk_usage"]

    for metric in required_metrics:
        if metric not in before_metrics or metric not in after_metrics:
            return None, f"Missing metric: {metric}"

        if before_metrics[metric] is None or after_metrics[metric] is None:
            return None, f"Invalid metric: {metric}"

        if not 0 <= before_metrics[metric] <= 100:
            return None, f"Invalid before value for {metric}"

        if not 0 <= after_metrics[metric] <= 100:
            return None, f"Invalid after value for {metric}"

    thresholds = {
        "cpu_usage": cpu_threshold,
        "ram_usage": ram_threshold,
        "disk_usage": disk_threshold
    }

    failed_checks = []

    for metric, threshold in thresholds.items():
        if after_metrics[metric] >= threshold:
            failed_checks.append(
                f"{metric} remains above the recovery threshold"
            )

    if not application_healthy:
        failed_checks.append("Application health check failed")

    recovered = len(failed_checks) == 0

    recovery = RecoveryRecord(
        recovery_id=f"RCV-{uuid.uuid4().hex[:8].upper()}",
        incident_id=incident_id,
        execution_id=execution_id,
        status="VERIFIED" if recovered else "FAILED",
        before_cpu_usage=before_metrics["cpu_usage"],
        after_cpu_usage=after_metrics["cpu_usage"],
        before_ram_usage=before_metrics["ram_usage"],
        after_ram_usage=after_metrics["ram_usage"],
        before_disk_usage=before_metrics["disk_usage"],
        after_disk_usage=after_metrics["disk_usage"],
        application_healthy=str(application_healthy),
        verification_details="; ".join(failed_checks)
        if failed_checks
        else "All recovery checks passed.",
        verified_at=datetime.now(timezone.utc)
    )

    try:
        db.add(recovery)

        if recovered:
            incident.status = "RESOLVED"
            incident.resolved_at = datetime.now(timezone.utc)
        else:
            incident.status = "VERIFYING"

        db.commit()
        db.refresh(recovery)

        return recovery, "Recovery verification completed"

    except Exception:
        db.rollback()
        raise
