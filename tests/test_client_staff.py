"""Client-owner staff list and removal tests (OV-093)."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings

ADMIN = {"Authorization": "Bearer test-administrator-token"}
PASSWORD = "a-long-client-passphrase"


@pytest.fixture
def db(tmp_path):
    return tmp_path / "staff.db"


@pytest.fixture
def client(db):
    settings = Settings(
        _env_file=None,
        database=db,
        silero_model=db.parent / "missing.onnx",
        admin_token="test-administrator-token",
        public_base_url="https://voice.example.com",
    )
    with TestClient(create_app(settings)) as c:
        yield c


def make_tenant(client, name):
    return client.post("/api/tenants", headers=ADMIN, json={"name": name, "greeting": "Hello"}).json()


def invite_and_accept(client, tenant_id, role, email, name):
    tok = client.post(f"/api/tenants/{tenant_id}/invites", headers=ADMIN, json={"role": role}).json()["token"]
    client.cookies.clear()
    res = client.post("/api/invites/accept", json={
        "token": tok, "name": name, "email": email, "password": PASSWORD,
    })
    assert res.status_code == 200
    cookies = dict(res.cookies)
    client.cookies.clear()
    return res.json()["user"], cookies


def test_client_owner_lists_and_removes_own_staff(client, db):
    a = make_tenant(client, "Clinic A")
    _, owner_cookies = invite_and_accept(client, a["id"], "owner", "owner@a.example", "Owner A")
    op_user, op_cookies = invite_and_accept(client, a["id"], "operator", "op@a.example", "Op A")
    _, _ = invite_and_accept(client, a["id"], "read-only", "ro@a.example", "Desk A")

    listing = client.get(f"/api/tenants/{a['id']}/staff", cookies=owner_cookies)
    assert listing.status_code == 200
    emails = [row["email"] for row in listing.json()]
    assert emails == ["owner@a.example", "op@a.example", "ro@a.example"]
    assert all("password_hash" not in row for row in listing.json())

    # Remove operator: session is revoked immediately and user row is deleted.
    removed = client.delete(f"/api/tenants/{a['id']}/staff/{op_user['id']}", cookies=owner_cookies)
    assert removed.status_code == 204
    assert client.get("/api/tenants", cookies=op_cookies).status_code == 401

    after = client.get(f"/api/tenants/{a['id']}/staff", cookies=owner_cookies)
    assert [row["email"] for row in after.json()] == ["owner@a.example", "ro@a.example"]

    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT 1 FROM users WHERE id=?", (op_user["id"],)).fetchone() is None
        audit = conn.execute(
            "SELECT action, target_id, target_email FROM audit_log WHERE action='staff.removed'",
        ).fetchone()
        assert audit == ("staff.removed", op_user["id"], "op@a.example")


def test_cross_tenant_staff_isolation(client):
    a = make_tenant(client, "Clinic A")
    b = make_tenant(client, "Clinic B")
    _, owner_a = invite_and_accept(client, a["id"], "owner", "owner@a.example", "Owner A")
    op_b, _ = invite_and_accept(client, b["id"], "operator", "op@b.example", "Op B")

    assert client.get(f"/api/tenants/{b['id']}/staff", cookies=owner_a).status_code == 404
    assert client.delete(f"/api/tenants/{b['id']}/staff/{op_b['id']}", cookies=owner_a).status_code == 404
    assert client.delete(f"/api/tenants/{a['id']}/staff/{op_b['id']}", cookies=owner_a).status_code == 404


def test_staff_role_and_privilege_boundaries(client):
    a = make_tenant(client, "Clinic A")
    owner1, owner1_cookies = invite_and_accept(client, a["id"], "owner", "owner1@a.example", "Owner 1")
    owner2, _ = invite_and_accept(client, a["id"], "owner", "owner2@a.example", "Owner 2")
    op, op_cookies = invite_and_accept(client, a["id"], "operator", "op@a.example", "Op A")
    _, ro_cookies = invite_and_accept(client, a["id"], "read-only", "ro@a.example", "Desk A")

    assert client.get(f"/api/tenants/{a['id']}/staff", cookies=op_cookies).status_code == 403
    assert client.get(f"/api/tenants/{a['id']}/staff", cookies=ro_cookies).status_code == 403
    assert client.delete(f"/api/tenants/{a['id']}/staff/{op['id']}", cookies=op_cookies).status_code == 403

    # Client owner cannot remove self or another client owner.
    assert client.delete(f"/api/tenants/{a['id']}/staff/{owner1['id']}", cookies=owner1_cookies).status_code == 400
    assert client.delete(f"/api/tenants/{a['id']}/staff/{owner2['id']}", cookies=owner1_cookies).status_code == 403

    # Platform admin CAN remove a client owner.
    assert client.delete(f"/api/tenants/{a['id']}/staff/{owner2['id']}", headers=ADMIN).status_code == 204


def test_removing_multi_tenant_operator_keeps_other_tenant_membership(client, db):
    a = make_tenant(client, "Clinic A")
    b = make_tenant(client, "Clinic B")
    # Create platform owner to provision a multi-tenant operator.
    assert client.post("/api/auth/setup", headers=ADMIN, json={
        "name": "Platform Owner", "email": "platform@example.com", "password": PASSWORD,
    }).status_code == 200
    op = client.post("/api/users", json={
        "name": "Shared Op", "email": "shared@example.com", "password": PASSWORD,
        "role": "operator", "tenant_ids": [a["id"], b["id"]],
    }).json()
    client.cookies.clear()

    _, owner_a = invite_and_accept(client, a["id"], "owner", "owner@a.example", "Owner A")
    assert client.delete(f"/api/tenants/{a['id']}/staff/{op['id']}", cookies=owner_a).status_code == 204

    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT 1 FROM users WHERE id=?", (op["id"],)).fetchone() is not None
        tenants = [r[0] for r in conn.execute(
            "SELECT tenant_id FROM tenant_members WHERE user_id=?", (op["id"],),
        ).fetchall()]
        assert tenants == [b["id"]]
