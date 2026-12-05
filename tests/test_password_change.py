"""Self-service password change (OV-050).

Evidence class: automated API tests against an in-process app and a temporary SQLite database.
"""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings

ADMIN = {"Authorization": "Bearer test-administrator-token"}
PASSWORD = "secure-passphrase"
NEW_PASSWORD = "brand-new-passphrase-9"
EMAIL = "owner@example.com"


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        _env_file=None,
        database=tmp_path / "password.db",
        silero_model=tmp_path / "missing.onnx",
        admin_token="test-administrator-token",
        public_base_url="https://voice.example.com",
    )
    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture
def owner(client):
    response = client.post("/api/auth/setup", headers=ADMIN, json={
        "name": "Owner", "email": EMAIL, "password": PASSWORD,
    })
    assert response.status_code == 200
    return response.json()["user"]


def login(client, email=EMAIL, password=PASSWORD):
    client.cookies.clear()
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    return response


def session_cookie(client):
    return client.cookies.get("omni_session")


def use_cookie(client, value):
    client.cookies.clear()
    client.cookies.set("omni_session", value, domain="testserver.local")


def change(client, current=PASSWORD, new=NEW_PASSWORD, **kwargs):
    return client.post(
        "/api/auth/password", json={"current_password": current, "new_password": new}, **kwargs,
    )


def test_change_replaces_the_password_and_is_audited(client, owner):
    response = change(client)
    assert response.status_code == 200 and response.json() == {"changed": True}
    assert login(client, password=PASSWORD).status_code == 401
    assert login(client, password=NEW_PASSWORD).status_code == 200
    entry = client.get("/api/audit").json()[0]
    assert entry["action"] == "user.password_changed"
    assert entry["actor"] == owner["id"] and entry["target_id"] == owner["id"]
    assert PASSWORD not in client.get("/api/audit").text
    assert NEW_PASSWORD not in client.get("/api/audit").text


def test_wrong_current_password_is_rejected_without_signing_out(client, owner):
    login(client)
    response = change(client, current="not-the-password")
    assert response.status_code == 403  # not 401: the console treats 401 as an expired session
    assert client.get("/api/auth/status").json()["authenticated"] is True
    assert login(client, password=PASSWORD).status_code == 200
    assert all(e["action"] != "user.password_changed" for e in client.get("/api/audit").json())


def test_other_sessions_are_revoked_and_the_current_one_survives(client, owner):
    login(client)
    first = session_cookie(client)
    login(client)
    second = session_cookie(client)
    assert first != second
    use_cookie(client, second)
    assert change(client).status_code == 200
    assert client.get("/api/auth/status").json()["authenticated"] is True
    use_cookie(client, first)
    assert client.get("/api/auth/status").json()["authenticated"] is False


@pytest.mark.parametrize("new", ["short", "x" * 129])
def test_new_password_must_meet_length_rules(client, owner, new):
    assert change(client, new=new).status_code == 422
    assert login(client, password=PASSWORD).status_code == 200


def test_new_password_must_differ_from_current(client, owner):
    assert change(client, new=PASSWORD).status_code == 422


def test_requires_an_account_session(client, owner):
    client.cookies.clear()
    assert change(client).status_code == 401
    assert change(client, headers=ADMIN).status_code == 401  # an API token has no account password


def test_any_member_role_can_change_their_own_password(client, owner):
    tenant = client.post("/api/tenants", headers=ADMIN, json={"name": "Clinic", "greeting": "Hello there"}).json()
    created = client.post("/api/users", json={
        "name": "Viewer", "email": "viewer@example.com", "password": PASSWORD,
        "role": "read-only", "tenant_ids": [tenant["id"]],
    })
    assert created.status_code == 201
    assert login(client, "viewer@example.com").status_code == 200
    assert change(client).status_code == 200
    assert login(client, "viewer@example.com", NEW_PASSWORD).status_code == 200


def test_cross_site_requests_are_rejected(client, owner):
    login(client)
    response = change(client, headers={"Origin": "https://evil.example.net"})
    assert response.status_code == 403
    assert login(client, password=PASSWORD).status_code == 200


def test_repeated_wrong_guesses_are_rate_limited(client, owner):
    login(client)
    codes = [change(client, current="wrong-password-guess").status_code for _ in range(12)]
    assert codes[0] == 403 and codes[-1] == 429


def test_audit_failure_rolls_the_change_back(client, owner):
    login(client)
    connection = sqlite3.connect(client.app.state.services.store.path)
    connection.execute("DROP TABLE audit_log")
    connection.commit()
    connection.close()
    with pytest.raises(Exception):
        change(client)
    assert login(client, password=PASSWORD).status_code == 200


def test_non_ascii_passwords_are_supported(client, owner):
    unicode_password = "pässwörd-über-123"
    assert change(client, new=unicode_password).status_code == 200
    assert login(client, password=unicode_password).status_code == 200
    assert change(client, current=unicode_password, new=unicode_password).status_code == 422


def test_account_removed_mid_request_gets_401_not_500(client, owner, monkeypatch):
    from omnivoice.store import Store

    tenant = client.post("/api/tenants", headers=ADMIN, json={"name": "Clinic", "greeting": "Hello there"}).json()
    client.post("/api/users", json={
        "name": "Viewer", "email": "viewer@example.com", "password": PASSWORD,
        "role": "read-only", "tenant_ids": [tenant["id"]],
    })
    viewer = next(u for u in client.get("/api/users").json() if u["email"] == "viewer@example.com")
    login(client, "viewer@example.com")
    original = Store.batch

    async def deleted_first(self, statements, must_change=None):
        await self.execute("DELETE FROM sessions WHERE user_id=?", (viewer["id"],))
        await self.execute("DELETE FROM tenant_members WHERE user_id=?", (viewer["id"],))
        await self.execute("DELETE FROM users WHERE id=?", (viewer["id"],))
        return await original(self, statements, must_change)

    monkeypatch.setattr(Store, "batch", deleted_first)
    assert change(client).status_code == 401
