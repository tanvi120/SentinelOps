
import json
import uuid
from datetime import datetime, timezone

import psutil
from sqlalchemy.orm import Session

from models.approval import Approval
from models.remediation_action import RemediationAction
from models.execution_record import ExecutionRecord


ALLOWED_ACTIONS = {
    "MEMORY_DIAGNOSTICS"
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
    """Execute an approved, allowlisted remediation action."""

    approval = (
        db.query(Approval)
        .filter(Approval.approval_id == approval_id)
        .first()
    )

    if not approval:
        return None, "Approval request not found"

    if approval.status != "APPROVED":
        return None, "Action does not have approved authorization"

    action = (
        db.query(RemediationAction)
        .filter(
            RemediationAction.action_id == approval.action_id,
            RemediationAction.incident_id == approval.incident_id
        )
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
        return None, "This action has already been executed or is running"

    execution = ExecutionRecord(
        execution_id=f"EXE-{uuid.uuid4().hex[:8].upper()}",
        incident_id=approval.incident_id,
        action_id=action.action_id,
        approval_id=approval.approval_id,
        status="RUNNING",
        started_at=datetime.now(timezone.utc)
    )

    try:
        db.add(execution)
        db.commit()
        db.refresh(execution)

    except Exception:
        db.rollback()
        raise

    try:
        if action.action_type == "MEMORY_DIAGNOSTICS":
            result = collect_memory_diagnostics()
        else:
            raise ValueError("Unsupported execution action")

        execution.execution_output = json.dumps(result, indent=4)
        execution.status = "SUCCESS"
        execution.completed_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(execution)

        return execution, "Approved action executed successfully"

    except Exception as error:
        db.rollback()

        execution = (
            db.query(ExecutionRecord)
            .filter(
                ExecutionRecord.execution_id == execution.execution_id
            )
            .first()
        )

        if execution:
            execution.status = "FAILED"
            execution.error_details = str(error)
            execution.completed_at = datetime.now(timezone.utc)
            db.commit()

        return None, "Execution failed"
