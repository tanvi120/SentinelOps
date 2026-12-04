"""Server-side recovery verification, history and direct-resolution block."""

import pytest

from models.recovery_record import RecoveryRecord
from models.incident import Incident
from tests.conftest import headers
from tests.helpers import (
    make_action,
    make_app,
    make_approved,
    make_incident,
    make_successful_execution,
)

HEALTHY = {"status": "healthy", "error": None}
UNHEALTHY = {"status": "unhealthy", "error": "Health endpoint returned HTTP 500"}
GOOD_METRICS = {"cpu_usage": 10.0, "ram_usage": 20.0, "disk_usage": 30.0}


@pytest.fixture()
def scenario(db):
    app = make_app(db)
    incident = make_incident(db, app_id=app.id)
    action = make_action(db, incident.incident_id)
    approval = make_approved(db, incident.incident_id, action.action_id)
    execution = make_successful_execution(
        db, incident.incident_id, action.action_id, approval.approval_id
    )
    return incident, execution


def patch_server_checks(monkeypatch, health, metrics=GOOD_METRICS):
    import app.api.recovery as recovery_api

    async def fake_health(url, timeout=5.0):
        return health

    monkeypatch.setattr(recovery_api, "check_application_health", fake_health)
    monkeypatch.setattr(recovery_api, "collect_server_metrics", lambda: dict(metrics))


def verify(client, incident, execution, **extra):
    return client.post(
        "/api/recovery/verify",
        headers=headers("operator"),
        json={
            "incident_id": incident.incident_id,
            "execution_id": execution.execution_id,
            **extra,
        },
    )


def test_healthy_fresh_check_resolves_incident(client, db, scenario, monkeypatch):
    incident, execution = scenario
    patch_server_checks(monkeypatch, HEALTHY)

    response = verify(client, incident, execution)

    assert response.status_code == 200
    assert response.json()["verification_source"] == "SERVER_FRESH_CHECK"
    assert response.json()["recovery"]["status"] == "VERIFIED"

    db.expire_all()
    assert db.get(Incident, incident.incident_id).status == "RESOLVED"


def test_client_supplied_claims_are_ignored(client, db, scenario, monkeypatch):
    """A client claiming health/metrics must not override the server's check."""

    incident, execution = scenario
    patch_server_checks(monkeypatch, UNHEALTHY)

    response = verify(
        client,
        incident,
        execution,
        application_healthy=True,
        before_metrics={"cpu_usage": 90, "ram_usage": 90, "disk_usage": 90},
        after_metrics={"cpu_usage": 1, "ram_usage": 1, "disk_usage": 1},
        manual_observation="everything is fine, trust me",
    )

    assert response.status_code == 200
    assert response.json()["recovery"]["status"] == "FAILED"

    db.expire_all()
    stored = db.get(Incident, incident.incident_id)
    assert stored.status == "VERIFYING"  # not resolved

    record = db.query(RecoveryRecord).one()
    assert record.application_healthy == "False"
    # The manual note is stored but explicitly labelled as not proof.
    assert "NOT used as proof" in record.verification_details


def test_unsuccessful_execution_cannot_be_used_for_recovery(client, db, scenario, monkeypatch):
    incident, execution = scenario
    execution.status = "FAILED"
    db.commit()
    patch_server_checks(monkeypatch, HEALTHY)

    assert verify(client, incident, execution).status_code == 400


def test_execution_of_another_incident_is_rejected(client, db, scenario, monkeypatch):
    incident, execution = scenario
    other = make_incident(db, fingerprint="other")
    patch_server_checks(monkeypatch, HEALTHY)

    assert verify(client, other, execution).status_code == 400


def test_host_incident_uses_server_metrics_thresholds(client, db, monkeypatch):
    incident = make_incident(db, fingerprint="host")
    action = make_action(db, incident.incident_id)
    approval = make_approved(db, incident.incident_id, action.action_id)
    execution = make_successful_execution(
        db, incident.incident_id, action.action_id, approval.approval_id
    )
    patch_server_checks(
        monkeypatch, None, {"cpu_usage": 99.0, "ram_usage": 10.0, "disk_usage": 10.0}
    )

    response = verify(client, incident, execution)
    assert response.json()["recovery"]["status"] == "FAILED"


def test_viewer_cannot_verify_recovery(client, scenario):
    incident, execution = scenario
    response = client.post(
        "/api/recovery/verify",
        headers=headers("viewer"),
        json={"incident_id": incident.incident_id, "execution_id": execution.execution_id},
    )
    assert response.status_code == 403


def test_direct_resolution_is_blocked_with_409(client, db):
    incident = make_incident(db)

    response = client.patch(
        f"/api/incidents/{incident.incident_id}/status",
        headers=headers("operator"),
        json={"status": "RESOLVED"},
    )

    assert response.status_code == 409
    assert "/api/recovery/verify" in response.json()["detail"]

    db.expire_all()
    assert db.get(Incident, incident.incident_id).status == "OPEN"


def test_other_status_transitions_still_work(client, db):
    incident = make_incident(db)

    response = client.patch(
        f"/api/incidents/{incident.incident_id}/status",
        headers=headers("operator"),
        json={"status": "INVESTIGATING"},
    )
    assert response.status_code == 200


def test_history_for_incident_without_recovery_is_empty_200(client, db):
    incident = make_incident(db)

    response = client.get(
        f"/api/recovery/{incident.incident_id}", headers=headers("viewer")
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total_recovery_attempts"] == 0
    assert body["recoveries"] == []


def test_history_for_unknown_incident_is_404(client):
    assert client.get(
        "/api/recovery/INC-DOES-NOT-EXIST", headers=headers("viewer")
    ).status_code == 404


def test_history_lists_attempts_newest_first(client, db, scenario, monkeypatch):
    incident, execution = scenario

    patch_server_checks(monkeypatch, UNHEALTHY)
    assert verify(client, incident, execution).status_code == 200
    patch_server_checks(monkeypatch, HEALTHY)
    assert verify(client, incident, execution).status_code == 200

    body = client.get(
        f"/api/recovery/{incident.incident_id}", headers=headers("viewer")
    ).json()

    assert body["total_recovery_attempts"] == 2
    assert [r["status"] for r in body["recoveries"]] == ["VERIFIED", "FAILED"]
