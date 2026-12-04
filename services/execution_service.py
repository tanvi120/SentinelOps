
import json
import uuid
from datetime import datetime, timezone

import psutil
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.approval import Approval
from models.remediation_action import RemediationAction
from models.execution_record import ExecutionRecord
from services.history_service import add_audit_event


ALLOWED_ACTIONS = {
    "MEMORY_DIAGNOSTICS",
    "RESET_DEMO_APP"
}

DEMO_RESET_PATH = "/api/recovery"
DEMO_HEALTH_PATH = "/health"
DEMO_RESET_TIMEOUT_SECONDS = 5.0


class RemediationRefused(Exception):
    """The requested remediation is outside the safe allowlist."""


def resolve_demo_reset_target(db: Session, incident_id: str):
    """
    Return (host, port) of the one application RESET_DEMO_APP may contact.

    The target is derived ONLY from the incident's own monitored application
    (never from client input) and must be an exact host:port match in
    settings.DEMO_REMEDIATION_TARGETS with the health path exactly /health.
    """

    from urllib.parse import urlsplit

    from core.config import settings
    from models.incident import Incident
    from models.monitored_app import MonitoredApp

    incident = (
        db.query(Incident)
        .filter(Incident.incident_id == incident_id)
        .first()
    )

    if not incident or incident.app_id is None:
        raise RemediationRefused(
            "RESET_DEMO_APP requires an incident linked to a monitored application"
        )

    app = (
        db.query(MonitoredApp)
        .filter(MonitoredApp.id == incident.app_id)
        .first()
    )

    if not app:
        raise RemediationRefused("Monitored application not found")

    parsed = urlsplit(app.health_url)

    try:
        port = parsed.port
    except ValueError:
        port = None

    host = (parsed.hostname or "").lower()

    if parsed.scheme != "http" or not host or port is None:
        raise RemediationRefused("Application URL is not an http host:port target")

    if parsed.path != DEMO_HEALTH_PATH or parsed.query or parsed.username:
        raise RemediationRefused("Application health path is not the demo /health path")

    if f"{host}:{port}" not in settings.DEMO_REMEDIATION_TARGETS:
        raise RemediationRefused(
            "Application is not on the demo remediation allowlist"
        )

    return host, port


def reset_demo_application(host: str, port: int):
    """
    Ask the dedicated demo application to clear its simulated failure.

    One fixed POST to /api/recovery on an allowlisted host:port. No shell, no
    redirects, no proxy, short timeout. The outcome is NOT trusted as proof of
    recovery; recovery is verified separately by a fresh server-side health check.
    """

    import http.client

    connection = http.client.HTTPConnection(
        host, port, timeout=DEMO_RESET_TIMEOUT_SECONDS
    )

    try:
        connection.request("POST", DEMO_RESET_PATH, body=b"")
        response = connection.getresponse()
        body = response.read(4096).decode("utf-8", errors="replace")
    finally:
        connection.close()

    if response.status != 200:
        raise RuntimeError(
            f"Demo application reset returned HTTP {response.status}"
        )

    return {
        "action": "RESET_DEMO_APP",
        "target": f"http://{host}:{port}{DEMO_RESET_PATH}",
        "http_status": response.status,
        "response": body,
        "note": (
            "Reset request accepted. Recovery is not assumed; "
            "verify with a fresh server-side health check."
        )
    }


def collect_memory_diagnostics():
    """Collect read-only memory information about running processes."""

    processes = []

    for process in psutil.process_iter(
        attrs=["pid", "name", "memory_info"]
    ):
        try:
            info = process.info
            memory_info = info.get("memory_info")

            if memory_info:
                processes.append({
                    "pid": info["pid"],
                    "name": info["name"],
                    "memory_mb": round(
                        memory_info.rss / (1024 * 1024), 2
                    )
                })

        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    processes.sort(
        key=lambda item: item["memory_mb"],
        reverse=True
    )

    return {
        "total_processes": len(processes),
        "top_memory_processes": processes[:10]
    }


def execute_approved_action(
    db: Session,
    approval_id: str
):
    """Execute an approved, allowlisted remediation action safely."""

    approval = (
        db.query(Approval)
        .filter(Approval.approval_id == approval_id)
        .first()
    )

    if not approval:
        return None, "Approval request not found"

    if approval.status != "APPROVED":
        return None, "Action does not have approved authorization"

    # Lock the action row so concurrent workers serialize execution attempts.
    action = (
        db.query(RemediationAction)
        .populate_existing()
        .filter(
            RemediationAction.action_id == approval.action_id,
            RemediationAction.incident_id == approval.incident_id
        )
        .with_for_update()
        .first()
    )

    if not action:
        return None, "Remediation action not found"

    if action.status != "APPROVED":
        return None, "Remediation action is not approved"

    if action.action_type not in ALLOWED_ACTIONS:
        return None, "Action type is not in the execution allowlist"

    if not action.requires_approval:
        return None, "This execution workflow requires an approval record"

    existing_execution = (
        db.query(ExecutionRecord)
        .filter(
            ExecutionRecord.action_id == action.action_id,
            ExecutionRecord.status.in_(["RUNNING", "SUCCESS"])
        )
        .first()
    )

    if existing_execution:
        db.rollback()
        return None, "This action has already been executed or is running"

    execution_id = f"EXE-{uuid.uuid4().hex[:8].upper()}"

    execution = ExecutionRecord(
        execution_id=execution_id,
        incident_id=approval.incident_id,
        action_id=action.action_id,
        approval_id=approval.approval_id,
        status="RUNNING",
        started_at=datetime.now(timezone.utc)
    )

    try:
        db.add(execution)

        add_audit_event(
            db,
            approval.incident_id,
            "EXECUTION_STARTED",
            f"Execution {execution_id} of action {action.action_id} "
            f"({action.action_type}) started under approval "
            f"{approval.approval_id} (approved by {approval.decided_by}).",
            "SYSTEM"
        )

        db.commit()
        db.refresh(execution)

    except IntegrityError:
        db.rollback()
        return None, "This action has already been executed or is running"

    except Exception:
        db.rollback()
        raise

    try:
        if action.action_type == "MEMORY_DIAGNOSTICS":
            result = collect_memory_diagnostics()
        elif action.action_type == "RESET_DEMO_APP":
            # Re-validate the target at execution time (defence in depth).
            host, port = resolve_demo_reset_target(db, action.incident_id)
            result = reset_demo_application(host, port)
        else:
            raise ValueError("Unsupported execution action")

        execution = (
            db.query(ExecutionRecord)
            .filter(ExecutionRecord.execution_id == execution_id)
            .first()
        )

        if not execution:
            raise RuntimeError("Execution record disappeared")

        execution.execution_output = json.dumps(result, indent=4)
        execution.status = "SUCCESS"
        execution.completed_at = datetime.now(timezone.utc)

        add_audit_event(
            db,
            approval.incident_id,
            "EXECUTION_SUCCEEDED",
            f"Execution {execution_id} of {action.action_type} completed "
            f"successfully. Recovery still requires server-side verification.",
            "SYSTEM"
        )

        db.commit()
        db.refresh(execution)

        return execution, "Approved action executed successfully"

    except Exception as error:
        db.rollback()

        failed_execution = (
            db.query(ExecutionRecord)
            .filter(ExecutionRecord.execution_id == execution_id)
            .first()
        )

        if failed_execution:
            failed_execution.status = "FAILED"
            failed_execution.error_details = str(error)
            failed_execution.completed_at = datetime.now(timezone.utc)

            add_audit_event(
                db,
                approval.incident_id,
                "EXECUTION_FAILED",
                f"Execution {execution_id} of {action.action_type} failed: "
                f"{str(error)[:300]}",
                "SYSTEM"
            )

            try:
                db.commit()
            except Exception:
                db.rollback()

        return None, "Execution failed"
