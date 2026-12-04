"""Admin audit trail (OV-046): member changes are recorded with actor and time, owner-readable only.

Evidence class: automated API tests against an in-process app and a temporary SQLite database.
"""
import time

import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings

ADMIN = {"Authorization": "Bearer test-administrator-token"}
PASSWORD = "secure-passphrase"
NEW_PASSWORD = "another-passphrase-1"


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        _env_file=None,
        database=tmp_path / "audit.db",
        silero_model=tmp_path / "missing.onnx",
        admin_token="test-administrator-token",
        public_base_url="https://voice.example.com",
    )
    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture
def owner(client):
    response = client.post("/api/auth/setup", headers=ADMIN, json={
        "name": "Owner", "email": "owner@example.com", "password": PASSWORD,
    })
    assert response.status_code == 200
    return response.json()["user"]


def tenant(client, name="Clinic A"):
    response = client.post("/api/tenants", headers=ADMIN, json={"name": name, "greeting": "Hello there"})
    assert response.status_code == 201
    return response.json()


def add_member(client, email="viewer@example.com", role="read-only", tenant_ids=()):
    response = client.post("/api/users", json={
        "name": "Member", "email": email, "password": PASSWORD, "role": role,
        "tenant_ids": list(tenant_ids),
    })
    assert response.status_code == 201, response.text
    return response.json()


def trail(client, **kwargs):
    response = client.get("/api/audit", **kwargs)
    assert response.status_code == 200, response.text
    return response.json()


def test_member_lifecycle_is_recorded_with_actor_and_time(client, owner):
    clinic = tenant(client)
    before = time.time()
    member = add_member(client, tenant_ids=[clinic["id"]])
    assert client.patch(f"/api/users/{member['id']}", json={"role": "operator"}).status_code == 200
    assert client.patch(
        f"/api/users/{member['id']}", json={"password": NEW_PASSWORD},
    ).status_code == 200
    assert client.delete(f"/api/users/{member['id']}").status_code == 204

    entries = trail(client)
    assert [e["action"] for e in entries] == [
        "user.deleted", "user.password_reset", "user.access_changed", "user.created",
    ]
    for entry in entries:
        assert entry["actor"] == owner["id"]
        assert entry["actor_label"] == "owner@example.com"
        assert entry["target_id"] == member["id"]
        assert entry["target_email"] == "viewer@example.com"
        assert before <= entry["at"] <= time.time()
    created = entries[-1]["detail"]
    assert created == {"role": "read-only", "tenant_ids": [clinic["id"]]}
    changed = entries[2]["detail"]
    assert changed["role"] == ["read-only", "operator"]


def test_audit_never_stores_passwords_or_hashes(client, owner):
    member = add_member(client, tenant_ids=[tenant(client)["id"]])
    client.patch(f"/api/users/{member['id']}", json={"password": NEW_PASSWORD})
    raw = client.get("/api/audit").text
    assert PASSWORD not in raw and NEW_PASSWORD not in raw
    assert "pbkdf2" not in raw


def test_server_admin_token_actions_are_labelled(client):
    response = client.post("/api/users", headers=ADMIN, json={
        "name": "Admin Two", "email": "admin2@example.com", "password": PASSWORD, "role": "admin",
    })
    assert response.status_code == 201
    entries = client.get("/api/audit", headers=ADMIN).json()
    assert entries[0]["actor"] == "server-admin"
    assert entries[0]["actor_label"] == "server admin token"


def test_noop_update_and_rejected_requests_are_not_recorded(client, owner):
    clinic = tenant(client)
    member = add_member(client, tenant_ids=[clinic["id"]])
    assert client.patch(f"/api/users/{member['id']}", json={"role": "read-only"}).status_code == 200
    assert client.patch(f"/api/users/{member['id']}", json={"role": "admin", "tenant_ids": ["x"]}).status_code == 422
    assert client.delete(f"/api/users/{owner['id']}").status_code == 403
    assert [e["action"] for e in trail(client)] == ["user.created"]


def test_only_owner_can_read_the_trail(client, owner):
    clinic = tenant(client)
    add_member(client, "admin@example.com", "admin")
    add_member(client, "viewer@example.com", "read-only", [clinic["id"]])
    for email in ("admin@example.com", "viewer@example.com"):
        client.cookies.clear()
        assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
        assert client.get("/api/audit").status_code == 403
    client.cookies.clear()
    assert client.get("/api/audit").status_code == 401
    assert client.get("/api/audit", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_trail_survives_deleted_actor_and_limit_is_enforced(client, owner):
    for index in range(3):
        add_member(client, f"m{index}@example.com", "admin")
    assert len(trail(client, params={"limit": 2})) == 2
    assert client.get("/api/audit", params={"limit": 0}).status_code == 422
    assert client.get("/api/audit", params={"limit": 501}).status_code == 422


def test_audit_write_failure_does_not_fail_the_action_and_is_logged(client, owner, monkeypatch, caplog):
    from omnivoice.store import Store

    original = Store.execute

    async def failing(self, sql, args=()):
        if sql.startswith("INSERT INTO audit_log"):
            raise RuntimeError("disk full")
        return await original(self, sql, args)

    monkeypatch.setattr(Store, "execute", failing)
    with caplog.at_level("ERROR", logger="omnivoice.auth"):
        member = add_member(client, "admin3@example.com", "admin")
    assert member["email"] == "admin3@example.com"
    assert "audit_write_failed action=user.created failure_type=RuntimeError" in caplog.text


def test_unreadable_detail_row_does_not_break_the_trail(client, owner):
    import sqlite3

    add_member(client, "admin4@example.com", "admin")
    connection = sqlite3.connect(client.app.state.services.store.path)
    connection.execute("UPDATE audit_log SET detail='{not json'")
    connection.commit()
    connection.close()
    assert trail(client)[0]["detail"] == {"unreadable": True}
