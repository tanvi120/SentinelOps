import platform
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from models.incident import Incident
from models.incident_evidence import IncidentEvidence
from models.incident_history import IncidentHistory
from models.execution_record import ExecutionRecord
from models.recovery_record import RecoveryRecord
from services.monitoring_state_service import (
    release_monitoring_state_for_incident
)

ACTIVE_STATUSES = [
    "OPEN",
    "INVESTIGATING",
    "PENDING_APPROVAL",
    "REMEDIATING",
    "VERIFYING"
]

SERVER_VERIFIED_TAG = "[SERVER-VERIFIED]"
MANUAL_NOTE_TAG = "[MANUAL OBSERVATION - recorded only, NOT used as proof]"


def collect_server_metrics():
    """Fresh CPU / RAM / disk readings taken by the SentinelOps server."""

    import psutil

    disk_path = "C:\\" if platform.system() == "Windows" else "/"

    return {
        "cpu_usage": float(psutil.cpu_percent(interval=0.5)),
        "ram_usage": float(psutil.virtual_memory().percent),
        "disk_usage": float(psutil.disk_usage(disk_path).percent)
    }


def get_recorded_before_metrics(db: Session, incident_id: str):
    """
    "Before" metrics come only from evidence SentinelOps itself recorded for
    this incident (never from the request). Returns None if none exist.
    """

    evidence = (
        db.query(IncidentEvidence)
        .filter(
            IncidentEvidence.incident_id == incident_id,
            IncidentEvidence.cpu_usage.isnot(None),
            IncidentEvidence.ram_usage.isnot(None),
            IncidentEvidence.disk_usage.isnot(None)
        )
        .order_by(IncidentEvidence.collected_at.asc())
        .first()
    )

    if not evidence:
        return None

    return {
        "cpu_usage": evidence.cpu_usage,
        "ram_usage": evidence.ram_usage,
        "disk_usage": evidence.disk_usage
    }


def verify_incident_recovery(
    db: Session,
    incident_id: str,
    execution_id: str,
    server_metrics: dict,
    server_health: dict | None,
    manual_observation: str | None = None,
    ram_threshold: float = 85.0,
    cpu_threshold: float = 85.0,
    disk_threshold: float = 90.0
):
    """
    Verify recovery using evidence gathered BY THE SERVER.

    ``server_metrics`` and ``server_health`` must come from fresh server-side
    telemetry / a fresh server-side health check. Nothing a client submits is
    treated as proof; a client's free-text observation is stored, clearly
    labelled, and ignored when deciding the outcome.

    * Incident linked to a monitored application: recovery requires a fresh
      healthy health check (``server_health``). Host metrics are recorded for
      context only, because they describe the SentinelOps host, not the
      remote application.
    * Incident with no application (host resource incident): recovery
      requires the fresh host metrics to be under the thresholds.
    """

    incident = (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )

    if not incident:
        return None, "Incident not found"

    if incident.status not in ACTIVE_STATUSES:
        return None, f"Incident is not active: {incident.status}"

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

    for metric in ("cpu_usage", "ram_usage", "disk_usage"):
        value = server_metrics.get(metric)

        if value is None or not 0 <= value <= 100:
            return None, f"Server telemetry unavailable: {metric}"

    before_metrics = get_recorded_before_metrics(db, incident_id) or {}

    failed_checks = []
    application_healthy = None

    if incident.app_id is not None:
        if server_health is None:
            return None, "Server-side health check unavailable"

        application_healthy = server_health.get("status") == "healthy"

        if not application_healthy:
            reason = server_health.get("error")

            failed_checks.append(
                "Fresh server-side health check failed"
                + (f": {reason}" if reason else "")
            )

    else:
        thresholds = {
            "cpu_usage": cpu_threshold,
            "ram_usage": ram_threshold,
            "disk_usage": disk_threshold
        }

        for metric, threshold in thresholds.items():
            if server_metrics[metric] >= threshold:
                failed_checks.append(
                    f"{metric} remains above the recovery threshold"
                )

    recovered = len(failed_checks) == 0

    basis = (
        "fresh server-side application health check"
        if incident.app_id is not None
        else "fresh server-side host telemetry"
    )

    summary = (
        f"{SERVER_VERIFIED_TAG} Recovery confirmed by {basis}."
        if recovered
        else f"{SERVER_VERIFIED_TAG} " + "; ".join(failed_checks)
    )

    details = summary

    if manual_observation and manual_observation.strip():
        details += (
            f"\n{MANUAL_NOTE_TAG}: {manual_observation.strip()[:1000]}"
        )

    recovery = RecoveryRecord(
        recovery_id=f"RCV-{uuid.uuid4().hex[:8].upper()}",
        incident_id=incident_id,
        execution_id=execution_id,
        status="VERIFIED" if recovered else "FAILED",
        before_cpu_usage=before_metrics.get("cpu_usage"),
        after_cpu_usage=server_metrics["cpu_usage"],
        before_ram_usage=before_metrics.get("ram_usage"),
        after_ram_usage=server_metrics["ram_usage"],
        before_disk_usage=before_metrics.get("disk_usage"),
        after_disk_usage=server_metrics["disk_usage"],
        application_healthy=(
            str(application_healthy)
            if application_healthy is not None
            else None
        ),
        verification_details=details,
        verified_at=datetime.now(timezone.utc)
    )

    try:
        db.add(recovery)

        previous_status = incident.status

        if recovered:
            incident.status = "RESOLVED"
            incident.resolved_at = datetime.now(timezone.utc)
            release_monitoring_state_for_incident(db, incident)
        else:
            incident.status = "VERIFYING"

        db.add(
            IncidentHistory(
                incident_id=incident_id,
                previous_status=previous_status,
                new_status=incident.status,
                event_type=(
                    "RECOVERY_VERIFIED" if recovered else "RECOVERY_FAILED"
                ),
                description=summary,
                performed_by="SYSTEM"
            )
        )

        db.commit()
        db.refresh(recovery)

        return recovery, "Recovery verification completed"

    except Exception:
        db.rollback()
        raise


def verify_monitored_app_recovery(
    db: Session,
    incident_id: str,
    successful_checks: int,
    required_checks: int = 3
):
    """
    Automatically verify monitored application recovery.

    The incident is resolved only after the required number
    of consecutive successful health checks.
    """

    incident = (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )

    if not incident:
        return None, "Incident not found"

    if incident.status not in ACTIVE_STATUSES:
        return None, f"Incident is not active: {incident.status}"

    if successful_checks < required_checks:
        return None, (
            f"Recovery pending: {successful_checks}/"
            f"{required_checks} successful checks"
        )

    now = datetime.now(timezone.utc)

    recovery = RecoveryRecord(
        recovery_id=f"RCV-{uuid.uuid4().hex[:8].upper()}",
        incident_id=incident_id,
        execution_id=None,
        status="VERIFIED",
        before_cpu_usage=None,
        after_cpu_usage=None,
        before_ram_usage=None,
        after_ram_usage=None,
        before_disk_usage=None,
        after_disk_usage=None,
        application_healthy="True",
        verification_details=(
            f"{SERVER_VERIFIED_TAG} Automatic application recovery verified "
            f"after {successful_checks} consecutive successful health checks."
        ),
        verified_at=now
    )

    try:
        db.add(recovery)

        previous_status = incident.status

        incident.status = "RESOLVED"
        incident.resolved_at = now
        release_monitoring_state_for_incident(db, incident)

        db.add(
            IncidentHistory(
                incident_id=incident_id,
                previous_status=previous_status,
                new_status="RESOLVED",
                event_type="RECOVERY_VERIFIED",
                description=(
                    f"Resolved after {successful_checks} consecutive "
                    f"successful health checks"
                ),
                performed_by="SYSTEM"
            )
        )

        db.commit()
        db.refresh(recovery)

        return recovery, "Application recovery successfully verified"

    except Exception:
        db.rollback()
        raise
