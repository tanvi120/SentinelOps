"""Authentication and role-based authorization, enforced server-side."""

import pytest

from tests.conftest import ADMIN_KEY, headers
from tests.helpers import make_action, make_incident, make_app

# (method, path) pairs covering every router. Path ids need not exist: the
# auth dependency runs before any lookup, so unauthenticated calls must be
# rejected with 401 regardless.
PROTECTED = [
    ("GET", "/api/incidents/"),
    ("POST", "/api/incidents/"),
    ("GET", "/api/incidents/X"),
    ("PATCH", "/api/incidents/X/status"),
    ("GET", "/api/monitored-apps/"),
    ("POST", "/api/monitored-apps/"),
    ("DELETE", "/api/monitored-apps/1"),
    ("GET", "/api/dashboard/overview"),
    ("GET", "/api/dashboard/applications"),
    ("GET", "/api/dashboard/incidents"),
    ("GET", "/api/dashboard/health-history"),
    ("POST", "/api/remediation/create"),
    ("GET", "/api/remediation/X"),
    ("POST", "/api/approvals/request"),
    ("GET", "/api/approvals/X"),
    ("POST", "/api/approvals/X/approve"),
    ("POST", "/api/approvals/X/reject"),
    ("POST", "/api/execution/execute"),
    ("GET", "/api/execution/X"),
    ("POST", "/api/recovery/verify"),
    ("GET", "/api/recovery/X"),
    ("POST", "/api/rca/investigate"),
]


def _request(client, method, path, hdrs=None):
    return client.request(method, path, headers=hdrs or {}, json={})


@pytest.mark.parametrize("method,path", PROTECTED)
def test_missing_key_is_401(client, method, path):
    response = _request(client, method, path)
    assert response.status_code == 401, (method, path, response.text)


@pytest.mark.parametrize("method,path", PROTECTED)
def test_wrong_key_is_401(client, method, path):
    response = _request(client, method, path, {"X-API-Key": "nope"})
    assert response.status_code == 401, (method, path)


def test_viewer_can_read_but_not_write(client):
    assert client.get("/api/incidents/", headers=headers("viewer")).status_code == 200

    write = client.post(
        "/api/incidents/",
        headers=headers("viewer"),
        json={"title": "t", "severity": "LOW"},
    )
    assert write.status_code == 403


def test_operator_can_create_incident(client):
    response = client.post(
        "/api/incidents/",
        headers=headers("operator"),
        json={"title": "t", "severity": "LOW"},
    )
    assert response.status_code == 200


def test_only_admin_may_delete_application(client, db):
    app = make_app(db)

    assert client.delete(
        f"/api/monitored-apps/{app.id}", headers=headers("operator")
    ).status_code == 403
    assert client.delete(
        f"/api/monitored-apps/{app.id}", headers=headers("viewer")
    ).status_code == 403
    assert client.delete(
        f"/api/monitored-apps/{app.id}", headers=headers("admin")
    ).status_code == 200


def test_only_admin_may_decide_approvals_and_execute(client, db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)

    created = client.post(
        "/api/approvals/request",
        headers=headers("operator"),
        json={"incident_id": incident.incident_id, "action_id": action.action_id},
    )
    assert created.status_code == 200
    approval_id = created.json()["approval"]["approval_id"]

    body = {"decision": "APPROVED"}

    for role in ("viewer", "operator"):
        assert client.post(
            f"/api/approvals/{approval_id}/approve", headers=headers(role), json=body
        ).status_code == 403

    assert client.post(
        "/api/execution/execute",
        headers=headers("operator"),
        json={"approval_id": approval_id},
    ).status_code == 403


def test_performed_by_comes_from_authenticated_identity_not_body(client, db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)

    created = client.post(
        "/api/approvals/request",
        headers=headers("operator"),
        # A spoofed identity in the body must be ignored.
        json={
            "incident_id": incident.incident_id,
            "action_id": action.action_id,
            "requested_by": "someone-else",
        },
    )
    approval_id = created.json()["approval"]["approval_id"]
    assert created.json()["approval"]["requested_by"] == "operator"

    decided = client.post(
        f"/api/approvals/{approval_id}/approve",
        headers=headers("admin"),
        json={"decision": "APPROVED", "decided_by": "spoofed"},
    )
    assert decided.status_code == 200
    assert decided.json()["approval"]["decided_by"] == "admin"

    changed = client.patch(
        f"/api/incidents/{incident.incident_id}/status",
        headers=headers("operator"),
        json={"status": "INVESTIGATING", "performed_by": "spoofed"},
    )
    assert changed.status_code == 200

    history = client.get(
        f"/api/incidents/{incident.incident_id}/history", headers=headers("viewer")
    ).json()["history"]
    performers = {event["performed_by"] for event in history}
    assert "operator" in performers
    assert "spoofed" not in performers


def test_unconfigured_key_never_authenticates(monkeypatch, client):
    from core.config import settings

    monkeypatch.setattr(settings, "VIEWER_API_KEY", None)

    # An empty / absent key must not match an unset configured key.
    assert client.get(
        "/api/incidents/", headers={"X-API-Key": ""}
    ).status_code == 401
    assert client.get("/api/incidents/").status_code == 401
    # The other roles still work.
    assert client.get(
        "/api/incidents/", headers={"X-API-Key": ADMIN_KEY}
    ).status_code == 200


def test_public_health_endpoint_needs_no_key(client):
    assert client.get("/health").status_code == 200


def test_cors_only_allows_configured_origins(client):
    allowed = client.options(
        "/api/incidents/",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    denied = client.options(
        "/api/incidents/",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in denied.headers
