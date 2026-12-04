"""Factories for building domain objects directly through the service layer."""

from models.execution_record import ExecutionRecord
from models.monitored_app import MonitoredApp
from services.approval_service import create_approval_request, decide_approval
from services.incident_service import create_incident
from services.remediation_service import create_remediation_action


def make_app(db, url="http://127.0.0.1:9000/health", name="demo-app"):
    app = MonitoredApp(
        name=name,
        health_url=url,
        environment="test",
        interval_seconds=30,
        failure_threshold=3,
        timeout_seconds=5.0,
        enabled=True,
    )
    db.add(app)
    db.commit()
    db.refresh(app)
    return app


def make_incident(db, app_id=None, fingerprint="fp-1", title="Test incident"):
    return create_incident(
        db=db,
        title=title,
        description="d",
        severity="HIGH",
        fingerprint=fingerprint,
        app_id=app_id,
    )


def make_action(db, incident_id, action_type="MEMORY_DIAGNOSTICS"):
    return create_remediation_action(
        db=db,
        incident_id=incident_id,
        root_cause="rc",
        action_type=action_type,
        description="desc",
        expected_outcome="out",
        risk_level="LOW",
        prerequisites="pre",
        rollback_instructions="rb",
        requires_approval=True,
    )


def make_approved(db, incident_id, action_id):
    approval, _ = create_approval_request(db, incident_id, action_id, "operator")
    approval, message = decide_approval(
        db, approval.approval_id, "APPROVED", "admin", "ok"
    )
    assert approval is not None, message
    return approval


def make_successful_execution(db, incident_id, action_id, approval_id):
    execution = ExecutionRecord(
        execution_id="EXE-TEST0001",
        incident_id=incident_id,
        action_id=action_id,
        approval_id=approval_id,
        status="SUCCESS",
    )
    db.add(execution)
    db.commit()
    return execution
