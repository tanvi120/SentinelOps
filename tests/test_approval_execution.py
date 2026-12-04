"""Remediation allowlist, approval gate and execution safety."""

from models.execution_record import ExecutionRecord
from models.incident_history import IncidentHistory
from services.execution_service import execute_approved_action
from services.approval_service import create_approval_request
from tests.conftest import headers
from tests.helpers import make_action, make_app, make_approved, make_incident

BODY = {
    "root_cause": "rc",
    "description": "d",
    "expected_outcome": "o",
    "prerequisites": "p",
    "rollback_instructions": "r",
}


def create_action_via_api(client, incident_id, action_type):
    return client.post(
        "/api/remediation/create",
        headers=headers("operator"),
        json={"incident_id": incident_id, "action_type": action_type, **BODY},
    )


def test_shell_or_arbitrary_action_types_are_rejected(client, db):
    incident = make_incident(db)

    for action_type in ("rm -rf /", "powershell -c calc", "RESTART_SERVICE", "$(id)"):
        response = create_action_via_api(client, incident.incident_id, action_type)
        assert response.status_code == 422, action_type


def test_client_cannot_disable_approval_or_set_risk(client, db):
    incident = make_incident(db)

    response = client.post(
        "/api/remediation/create",
        headers=headers("operator"),
        json={
            "incident_id": incident.incident_id,
            "action_type": "MEMORY_DIAGNOSTICS",
            "requires_approval": False,
            "risk_level": "LOW",
            **BODY,
        },
    )

    assert response.status_code == 200
    assert response.json()["action"]["requires_approval"] is True


def test_reset_demo_app_refused_for_incident_without_app(client, db):
    incident = make_incident(db)
    response = create_action_via_api(client, incident.incident_id, "RESET_DEMO_APP")
    assert response.status_code == 400


def test_reset_demo_app_refused_for_non_allowlisted_target(client, db):
    app = make_app(db, url="http://127.0.0.1:9999/health")  # port not allowlisted
    incident = make_incident(db, app_id=app.id)

    response = create_action_via_api(client, incident.incident_id, "RESET_DEMO_APP")
    assert response.status_code == 400
    assert "allowlist" in response.json()["detail"]


def test_reset_demo_app_refused_for_wrong_health_path(client, db):
    app = make_app(db, url="http://127.0.0.1:9000/admin")
    incident = make_incident(db, app_id=app.id)

    assert create_action_via_api(
        client, incident.incident_id, "RESET_DEMO_APP"
    ).status_code == 400


def test_reset_demo_app_allowed_for_allowlisted_target(client, db):
    app = make_app(db, url="http://127.0.0.1:9000/health")
    incident = make_incident(db, app_id=app.id)

    response = create_action_via_api(client, incident.incident_id, "RESET_DEMO_APP")
    assert response.status_code == 200
    assert response.json()["action"]["risk_level"] == "MEDIUM"


def test_reset_demo_app_target_is_revalidated_at_execution(db, monkeypatch):
    """Defence in depth: allowlist shrinking after approval blocks execution."""

    from core.config import settings

    app = make_app(db, url="http://127.0.0.1:9000/health")
    incident = make_incident(db, app_id=app.id)
    action = make_action(db, incident.incident_id, "RESET_DEMO_APP")
    approval = make_approved(db, incident.incident_id, action.action_id)

    monkeypatch.setattr(settings, "DEMO_REMEDIATION_TARGETS", ["127.0.0.1:1"])

    called = []
    import services.execution_service as execution_service

    monkeypatch.setattr(
        execution_service, "reset_demo_application", lambda *a: called.append(a)
    )

    execution, _ = execute_approved_action(db, approval.approval_id)

    assert called == []  # never contacted the (now disallowed) target
    stored = db.query(ExecutionRecord).one()
    assert stored.status == "FAILED"


def test_unapproved_action_cannot_be_executed(db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)
    approval, _ = create_approval_request(
        db, incident.incident_id, action.action_id, "operator"
    )

    execution, message = execute_approved_action(db, approval.approval_id)

    assert execution is None
    assert db.query(ExecutionRecord).count() == 0


def test_rejected_approval_cannot_be_executed(client, db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)
    approval, _ = create_approval_request(
        db, incident.incident_id, action.action_id, "operator"
    )
    client.post(
        f"/api/approvals/{approval.approval_id}/reject",
        headers=headers("admin"),
        json={"decision": "REJECTED"},
    )

    execution, _ = execute_approved_action(db, approval.approval_id)
    assert execution is None


def test_approved_diagnostics_execute_once_and_are_audited(client, db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)
    approval = make_approved(db, incident.incident_id, action.action_id)

    first = client.post(
        "/api/execution/execute",
        headers=headers("admin"),
        json={"approval_id": approval.approval_id},
    )
    assert first.status_code == 200
    assert first.json()["execution"]["status"] == "SUCCESS"

    second = client.post(
        "/api/execution/execute",
        headers=headers("admin"),
        json={"approval_id": approval.approval_id},
    )
    assert second.status_code == 400

    db.expire_all()
    assert db.query(ExecutionRecord).count() == 1

    events = {
        h.event_type
        for h in db.query(IncidentHistory).filter(
            IncidentHistory.incident_id == incident.incident_id
        )
    }
    assert {"APPROVAL_REQUESTED", "EXECUTION_STARTED", "EXECUTION_SUCCEEDED"} <= events


def test_duplicate_pending_approval_returns_existing(db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)

    first, _ = create_approval_request(db, incident.incident_id, action.action_id, "a")
    second, message = create_approval_request(db, incident.incident_id, action.action_id, "b")

    assert first.approval_id == second.approval_id
    assert "already exists" in message
