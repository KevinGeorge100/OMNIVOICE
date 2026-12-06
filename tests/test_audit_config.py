"""Audit coverage for admin configuration (OV-051): lines, tools, knowledge and outbound dialing.

Evidence class: automated API tests against an in-process app and a temporary SQLite database.
No carrier or provider is contacted (the carrier HTTP client is stubbed).
"""
import sqlite3
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from omnivoice.app import create_app
from omnivoice.config import Settings

ADMIN = {"Authorization": "Bearer test-administrator-token"}
PASSWORD = "secure-passphrase"
TOOL = {
    "name": "crm_lookup", "description": "Look up a customer record", "kind": "read",
    "url": "https://crm.example.com/secret-path", "parameters": {"type": "object", "properties": {}},
    "auth_env": "OMNI_TOOL_CRM_KEY",
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    settings = Settings(
        _env_file=None,
        database=tmp_path / "audit-config.db",
        silero_model=tmp_path / "missing.onnx",
        admin_token="test-administrator-token",
        public_base_url="https://voice.example.com",
        semantic_enabled=False,
    )
    monkeypatch.setattr(Settings, "missing_voice_settings", lambda self: [])

    async def public(url):
        return None

    monkeypatch.setattr("omnivoice.app.validate_public_url", public)
    app = create_app(settings)
    with TestClient(app) as client:
        app.state.services.vad = SimpleNamespace(session=lambda: SimpleNamespace())
        yield client


@pytest.fixture
def owner(client):
    response = client.post("/api/auth/setup", headers=ADMIN, json={
        "name": "Owner", "email": "owner@example.com", "password": PASSWORD,
    })
    assert response.status_code == 200
    return response.json()["user"]


@pytest.fixture
def clinic(client, owner):
    response = client.post("/api/tenants", headers=ADMIN, json={"name": "Clinic A", "greeting": "Hello there"})
    assert response.status_code == 201
    tenant = response.json()
    tenant["base"] = f"/api/tenants/{tenant['id']}"
    return tenant


def trail(client, **kwargs):
    response = client.get("/api/audit", **kwargs)
    assert response.status_code == 200, response.text
    return response.json()


def latest(client, action):
    return next(e for e in trail(client) if e["action"] == action)


def test_line_registration_is_audited_with_the_acting_owner(client, owner, clinic):
    response = client.post(clinic["base"] + "/lines", json={"provider": "vobiz", "number": "+912200000001"})
    assert response.status_code == 201
    entry = latest(client, "line.added")
    assert entry["actor"] == owner["id"] and entry["actor_label"] == "owner@example.com"
    assert entry["target_id"] == response.json()["id"]
    assert entry["detail"] == {"tenant_id": clinic["id"], "provider": "vobiz", "number": "+912200000001"}
    assert "stream_secret" not in client.get("/api/audit").text


def test_duplicate_line_is_a_409_and_is_not_audited(client, owner, clinic):
    body = {"provider": "vobiz", "number": "+912200000002"}
    assert client.post(clinic["base"] + "/lines", json=body).status_code == 201
    assert client.post(clinic["base"] + "/lines", json=body).status_code == 409
    assert [e["action"] for e in trail(client)].count("line.added") == 1


def test_tool_registration_is_audited_without_endpoint_or_secret_name(client, owner, clinic):
    assert client.post(clinic["base"] + "/tools", headers=ADMIN, json=TOOL).status_code == 200
    first = latest(client, "tool.registered")
    assert first["actor"] == "server-admin"
    assert first["detail"] == {"tenant_id": clinic["id"], "name": "crm_lookup", "kind": "read", "replaced": False}
    assert client.post(clinic["base"] + "/tools", headers=ADMIN, json=TOOL).status_code == 200
    assert latest(client, "tool.registered")["detail"]["replaced"] is True
    raw = client.get("/api/audit").text
    assert "secret-path" not in raw and "OMNI_TOOL_CRM_KEY" not in raw


def test_knowledge_changes_are_audited(client, owner, clinic):
    faq = client.post(clinic["base"] + "/faqs", json={"question": "Where are you?", "answer": "In Pune."})
    assert faq.status_code == 201
    added = latest(client, "knowledge.faq_added")
    assert added["target_id"] == faq.json()["id"]
    assert added["detail"]["title"] == "Where are you?" and added["detail"]["tenant_id"] == clinic["id"]
    assert "In Pune." not in client.get("/api/audit").text  # titles only, not content

    document = client.post(
        clinic["base"] + "/documents", files={"file": ("hours.txt", b"Open nine to five.", "text/plain")},
    )
    assert document.status_code == 201
    assert latest(client, "knowledge.document_added")["detail"]["title"] == "hours.txt"

    assert client.delete(clinic["base"] + f"/knowledge/{faq.json()['id']}").status_code == 200
    removed = latest(client, "knowledge.deleted")
    assert removed["target_id"] == faq.json()["id"]
    assert removed["detail"] == {"tenant_id": clinic["id"], "kind": "faq", "title": "Where are you?"}


def test_deleting_a_missing_item_is_a_404_and_is_not_audited(client, owner, clinic):
    assert client.delete(clinic["base"] + "/knowledge/missing").status_code == 404
    assert all(e["action"] != "knowledge.deleted" for e in trail(client))


def test_tenant_token_actions_are_labelled(client, owner, clinic):
    headers = {"Authorization": f"Bearer {clinic['api_token']}"}
    assert client.post(clinic["base"] + "/faqs", headers=headers, json={"question": "Q one?", "answer": "A one."}).status_code == 201
    client.cookies.clear()
    client.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD})
    entry = latest(client, "knowledge.faq_added")
    assert entry["actor"] == f"tenant-token:{clinic['id']}"
    assert entry["actor_label"] == "enterprise API token"


def test_members_without_admin_cannot_change_config_and_nothing_is_recorded(client, owner, clinic):
    client.post("/api/users", json={
        "name": "Viewer", "email": "viewer@example.com", "password": PASSWORD,
        "role": "operator", "tenant_ids": [clinic["id"]],
    })
    before = len(trail(client))
    client.cookies.clear()
    client.post("/api/auth/login", json={"email": "viewer@example.com", "password": PASSWORD})
    assert client.post(clinic["base"] + "/faqs", json={"question": "Q one?", "answer": "A one."}).status_code == 403
    assert client.post(clinic["base"] + "/lines", json={"provider": "vobiz", "number": "+912200000003"}).status_code == 403
    client.cookies.clear()
    client.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD})
    assert len(trail(client)) == before


def test_config_change_rolls_back_when_the_audit_write_fails(client, owner, clinic):
    connection = sqlite3.connect(client.app.state.services.store.path)
    connection.execute("DROP TABLE audit_log")
    connection.commit()
    connection.close()
    with pytest.raises(Exception):
        client.post(clinic["base"] + "/lines", json={"provider": "vobiz", "number": "+912200000004"})
    with pytest.raises(Exception):
        client.post(clinic["base"] + "/faqs", json={"question": "Q one?", "answer": "A one."})
    assert client.get(clinic["base"] + "/lines").json() == []
    assert client.get(clinic["base"] + "/knowledge").json() == []


def test_outbound_dial_is_audited_before_the_carrier_is_called(client, owner, clinic, monkeypatch):
    settings = client.app.state.services.settings
    settings.enable_outbound = True
    settings.vobiz_auth_id = SecretStr("MA_SYNTHETIC")
    settings.vobiz_auth_token = SecretStr("synthetic-token")
    line = client.post(clinic["base"] + "/lines", json={"provider": "vobiz", "number": "+912200000005"}).json()
    post = AsyncMock(return_value=httpx.Response(200, json={}, request=httpx.Request("POST", "https://api.vobiz.ai")))
    monkeypatch.setattr(client.app.state.services.http, "post", post)
    body = {"line_id": line["id"], "to": "+919000000099", "consent_confirmed": True}

    refused = client.post(clinic["base"] + "/dial", json={**body, "consent_confirmed": False})
    assert refused.status_code == 409 and post.await_count == 0
    assert all(e["action"] != "call.dial_requested" for e in trail(client))

    assert client.post(clinic["base"] + "/dial", json=body).status_code == 200
    entry = latest(client, "call.dial_requested")
    assert entry["detail"].pop("correlation_id")
    assert entry["detail"] == {"tenant_id": clinic["id"], "line_id": line["id"], "provider": "vobiz"}
    assert entry["actor"] == owner["id"]
    assert "+919000000099" not in client.get("/api/audit").text  # callee numbers are caller data

    connection = sqlite3.connect(client.app.state.services.store.path)
    connection.execute("DROP TABLE audit_log")
    connection.commit()
    connection.close()
    calls = post.await_count
    with pytest.raises(Exception):
        client.post(clinic["base"] + "/dial", json=body)
    assert post.await_count == calls  # no audit record, no spend


def vobiz_line(client, clinic, number="+912200000010"):
    return client.post(clinic["base"] + "/lines", json={"provider": "vobiz", "number": number}).json()


def enable_dialing(client, monkeypatch, response):
    settings = client.app.state.services.settings
    settings.enable_outbound = True
    settings.vobiz_auth_id = SecretStr("MA_SYNTHETIC")
    settings.vobiz_auth_token = SecretStr("synthetic-token")
    post = AsyncMock(side_effect=response) if isinstance(response, Exception) else AsyncMock(return_value=response)
    monkeypatch.setattr(client.app.state.services.http, "post", post)
    return post


def test_viewing_a_carrier_connection_secret_is_audited(client, owner, clinic):
    line = vobiz_line(client, clinic)
    response = client.get(clinic["base"] + f"/lines/{line['id']}/connection")
    assert response.status_code == 200 and "webhook_url" in response.json()
    entry = latest(client, "line.connection_viewed")
    assert entry["actor"] == owner["id"] and entry["target_id"] == line["id"]
    assert entry["detail"] == {"tenant_id": clinic["id"], "provider": "vobiz"}
    raw = client.get("/api/audit").text
    assert response.json()["webhook_url"] not in raw  # the audit row never holds the secret URL


def test_connection_view_without_secret_or_with_errors_is_not_audited(client, owner, clinic):
    twilio = client.post(clinic["base"] + "/lines", json={"provider": "twilio", "number": "+912200000011"}).json()
    assert client.get(clinic["base"] + f"/lines/{twilio['id']}/connection").status_code == 200
    assert client.get(clinic["base"] + "/lines/nope/connection").status_code == 404
    assert all(e["action"] != "line.connection_viewed" for e in trail(client))


def test_secret_is_not_returned_when_the_audit_write_fails(client, owner, clinic):
    line = vobiz_line(client, clinic)
    connection = sqlite3.connect(client.app.state.services.store.path)
    connection.execute("DROP TABLE audit_log")
    connection.commit()
    connection.close()
    with pytest.raises(Exception):
        client.get(clinic["base"] + f"/lines/{line['id']}/connection")


def test_dial_outcome_is_recorded_with_a_correlation_id(client, owner, clinic, monkeypatch):
    line = vobiz_line(client, clinic)
    ok = httpx.Response(200, json={}, request=httpx.Request("POST", "https://api.vobiz.ai"))
    enable_dialing(client, monkeypatch, ok)
    body = {"line_id": line["id"], "to": "+919000000099", "consent_confirmed": True}
    response = client.post(clinic["base"] + "/dial", json=body)
    assert response.status_code == 200
    correlation = response.json()["correlation_id"]
    requested, submitted = latest(client, "call.dial_requested"), latest(client, "call.dial_submitted")
    assert requested["detail"]["correlation_id"] == correlation == submitted["detail"]["correlation_id"]
    assert submitted["detail"]["status"] == 200 and submitted["actor"] == owner["id"]
    assert all(e["action"] != "line.connection_viewed" for e in trail(client))  # dialing is not a secret view
    assert "+919000000099" not in client.get("/api/audit").text


def test_failed_dial_records_the_failure_class_not_the_body(client, owner, clinic, monkeypatch):
    line = vobiz_line(client, clinic)
    rejected = httpx.Response(
        401, text="secret carrier body", request=httpx.Request("POST", "https://api.vobiz.ai"),
    )
    enable_dialing(client, monkeypatch, rejected)
    body = {"line_id": line["id"], "to": "+919000000099", "consent_confirmed": True}
    response = client.post(clinic["base"] + "/dial", json=body)
    assert response.status_code == 502
    correlation = response.headers["x-correlation-id"]
    failed = latest(client, "call.dial_failed")
    assert failed["detail"]["correlation_id"] == correlation and failed["detail"]["status"] == 401
    assert "secret carrier body" not in client.get("/api/audit").text

    enable_dialing(client, monkeypatch, httpx.ConnectTimeout("slow"))
    assert client.post(clinic["base"] + "/dial", json=body).status_code == 502
    timed_out = latest(client, "call.dial_failed")
    assert timed_out["detail"]["status"] is None and timed_out["detail"]["error"] == "ConnectTimeout"


def test_losing_the_outcome_record_does_not_hide_a_submitted_call(client, owner, clinic, monkeypatch):
    from omnivoice.store import Store

    line = vobiz_line(client, clinic)
    ok = httpx.Response(200, json={}, request=httpx.Request("POST", "https://api.vobiz.ai"))
    enable_dialing(client, monkeypatch, ok)
    original = Store.batch

    async def fail_outcome(self, statements, must_change=None):
        if any("dial_submitted" in str(s) for s in statements):
            raise sqlite3.OperationalError("disk full")
        return await original(self, statements, must_change)

    monkeypatch.setattr(Store, "batch", fail_outcome)
    body = {"line_id": line["id"], "to": "+919000000099", "consent_confirmed": True}
    response = client.post(clinic["base"] + "/dial", json=body)
    assert response.status_code == 200 and response.json()["submitted"] is True


def test_knowledge_titles_in_the_trail_are_capped(client, owner, clinic):
    long_question = "Q" * 300 + "?"
    assert client.post(clinic["base"] + "/faqs", json={"question": long_question[:500], "answer": "A."}).status_code == 201
    assert len(latest(client, "knowledge.faq_added")["detail"]["title"]) == 120
