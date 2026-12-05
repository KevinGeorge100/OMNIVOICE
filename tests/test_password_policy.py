"""Password policy beyond length and the offline owner-password reset (OV-052).

Evidence class: automated tests against an in-process app and temporary SQLite databases.
"""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings
from omnivoice.passwords import weakness
from omnivoice.reset_owner import main as reset_main

ADMIN = {"Authorization": "Bearer test-administrator-token"}
GOOD = "secure-passphrase"
EMAIL = "owner@example.com"


def make_settings(tmp_path):
    return Settings(
        _env_file=None, database=tmp_path / "policy.db", silero_model=tmp_path / "missing.onnx",
        admin_token="test-administrator-token", public_base_url="https://voice.example.com",
    )


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(make_settings(tmp_path))) as client:
        yield client


@pytest.fixture
def owner(client):
    response = client.post("/api/auth/setup", headers=ADMIN, json={
        "name": "Owner", "email": EMAIL, "password": GOOD,
    })
    assert response.status_code == 200
    return response.json()["user"]


@pytest.mark.parametrize("password", [
    "password1234", "Password1234", "123456789012", "qwertyuiopasdf", "aaaaaaaaaaaa",
    "ownerowner123", "Owner@Example.com1", "letmein123456", "abababababab",
])
def test_weak_passwords_are_named(password):
    assert weakness(password, EMAIL) is not None


@pytest.mark.parametrize("password", [GOOD, "brand-new-passphrase-9", "pässwörd-über-123", "correct horse battery"])
def test_reasonable_passwords_pass(password):
    assert weakness(password, EMAIL) is None


def test_setup_rejects_a_weak_password(client):
    response = client.post("/api/auth/setup", headers=ADMIN, json={
        "name": "Owner", "email": EMAIL, "password": "password1234",
    })
    assert response.status_code == 422
    assert client.get("/api/auth/status").json()["setup_required"] is True


def test_member_create_and_reset_reject_weak_passwords(client, owner):
    weak = client.post("/api/users", json={
        "name": "Member", "email": "m@example.com", "password": "letmein123456", "role": "admin",
    })
    assert weak.status_code == 422
    created = client.post("/api/users", json={
        "name": "Member", "email": "m@example.com", "password": GOOD, "role": "admin",
    })
    assert created.status_code == 201
    uid = created.json()["id"]
    assert client.patch(f"/api/users/{uid}", json={"password": "m@example.com1"}).status_code == 422
    assert client.patch(f"/api/users/{uid}", json={"password": "qwertyuiopasdf"}).status_code == 422
    assert client.patch(f"/api/users/{uid}", json={"password": "another-passphrase-1"}).status_code == 200


def test_self_service_change_rejects_a_weak_password(client, owner):
    assert client.post("/api/auth/login", json={"email": EMAIL, "password": GOOD}).status_code == 200
    response = client.post("/api/auth/password", json={
        "current_password": GOOD, "new_password": "ownerowner123",
    })
    assert response.status_code == 422
    assert client.post("/api/auth/login", json={"email": EMAIL, "password": GOOD}).status_code == 200


def test_existing_weak_passwords_can_still_sign_in(tmp_path):
    settings = make_settings(tmp_path)
    with TestClient(create_app(settings)) as client:
        client.post("/api/auth/setup", headers=ADMIN, json={"name": "Owner", "email": EMAIL, "password": GOOD})
        from omnivoice.store import password_hash

        connection = sqlite3.connect(settings.database)
        connection.execute("UPDATE users SET password_hash=?", (password_hash("password1234"),))
        connection.commit()
        connection.close()
        client.cookies.clear()
        assert client.post("/api/auth/login", json={"email": EMAIL, "password": "password1234"}).status_code == 200


# ---- offline owner reset ----

def seeded(tmp_path):
    settings = make_settings(tmp_path)
    with TestClient(create_app(settings)) as client:
        client.post("/api/auth/setup", headers=ADMIN, json={"name": "Owner", "email": EMAIL, "password": GOOD})
        client.post("/api/auth/login", json={"email": EMAIL, "password": GOOD})
    return settings


def test_offline_reset_replaces_the_owner_password_and_signs_everyone_out(tmp_path):
    settings = seeded(tmp_path)
    assert reset_main(["--password-stdin"], settings=settings, stdin_lines=["fresh-reset-passphrase-7"]) == 0
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/auth/login", json={"email": EMAIL, "password": GOOD}).status_code == 401
        assert client.post("/api/auth/login", json={"email": EMAIL, "password": "fresh-reset-passphrase-7"}).status_code == 200
        trail = client.get("/api/audit").json()
    entry = next(e for e in trail if e["action"] == "user.password_reset_offline")
    assert entry["actor"] == "offline-reset" and entry["actor_label"] == "offline reset command"
    assert entry["target_email"] == EMAIL
    assert "fresh-reset-passphrase-7" not in str(trail)


def test_offline_reset_revokes_existing_sessions(tmp_path):
    settings = seeded(tmp_path)
    connection = sqlite3.connect(settings.database)
    before = connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    connection.close()
    assert before >= 1
    assert reset_main(["--password-stdin"], settings=settings, stdin_lines=["fresh-reset-passphrase-7"]) == 0
    connection = sqlite3.connect(settings.database)
    assert connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
    connection.close()


def test_offline_reset_refuses_a_weak_password_and_changes_nothing(tmp_path):
    settings = seeded(tmp_path)
    assert reset_main(["--password-stdin"], settings=settings, stdin_lines=["password1234"]) != 0
    assert reset_main(["--password-stdin"], settings=settings, stdin_lines=["short"]) != 0
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/auth/login", json={"email": EMAIL, "password": GOOD}).status_code == 200


def test_offline_reset_needs_an_existing_owner_and_database(tmp_path):
    settings = make_settings(tmp_path)  # no database yet
    assert reset_main(["--password-stdin"], settings=settings, stdin_lines=["fresh-reset-passphrase-7"]) != 0
    assert not settings.database.exists()  # it never creates a database
