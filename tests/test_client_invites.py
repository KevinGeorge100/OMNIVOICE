"""Client-owner invites (OV-088): a client's own administrator joins by one-time link.

The hospital never needs the platform administrator token. The client owner is scoped to one
tenant: it manages that client's content and staff, never other clients, and never tools,
phone lines or outbound dialling, which stay with the platform admin.
"""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings

ADMIN = {"Authorization": "Bearer test-administrator-token"}
PASSWORD = "a-long-client-passphrase"


@pytest.fixture
def db(tmp_path):
    return tmp_path / "invites.db"


@pytest.fixture
def client(db):
    settings = Settings(
        _env_file=None,
        database=db,
        silero_model=db.parent / "missing.onnx",
        admin_token="test-administrator-token",
        public_base_url="https://voice.example.com",
    )
    with TestClient(create_app(settings)) as client:
        yield client


def make_tenant(client, name):
    body = {"name": name, "greeting": "Hello"}
    return client.post("/api/tenants", headers=ADMIN, json=body).json()


def invite(client, tenant, role="owner", headers=ADMIN, email=None):
    payload = {"role": role}
    if email:
        payload["email"] = email
    return client.post(f"/api/tenants/{tenant['id']}/invites", headers=headers, json=payload)


def accept(client, token, email="owner@clinic.example", name="Clinic Owner", password=PASSWORD):
    return client.post("/api/invites/accept", json={
        "token": token, "name": name, "email": email, "password": password,
    })


def test_hospital_joins_by_invite_without_the_admin_token(client):
    tenant = make_tenant(client, "Sunrise Clinic")
    created = invite(client, tenant)
    assert created.status_code == 201
    token = created.json()["token"]

    looked = client.post("/api/invites/lookup", json={"token": token})
    assert looked.status_code == 200
    assert looked.json() == {"tenant": "Sunrise Clinic", "role": "owner", "email": None}

    joined = accept(client, token)
    assert joined.status_code == 200
    assert joined.json()["user"]["role"] == "client-owner"
    assert "omni_session" in joined.cookies
    status = client.get("/api/auth/status").json()
    assert status["authenticated"] is True and status["user"]["role"] == "client-owner"

    # The session sees only its own client.
    assert [t["name"] for t in client.get("/api/tenants").json()] == ["Sunrise Clinic"]


def test_invite_is_single_use_and_unknown_tokens_look_alike(client):
    tenant = make_tenant(client, "One Use Clinic")
    token = invite(client, tenant).json()["token"]
    assert accept(client, token).status_code == 200
    client.cookies.clear()
    again = accept(client, token, email="second@clinic.example")
    assert again.status_code == 404
    assert client.post("/api/invites/lookup", json={"token": token}).status_code == 404
    unknown = client.post("/api/invites/lookup", json={"token": "x" * 43})
    assert unknown.status_code == 404
    assert unknown.json()["detail"] == again.json()["detail"]


def test_expired_invite_is_refused(client, db):
    tenant = make_tenant(client, "Late Clinic")
    token = invite(client, tenant).json()["token"]
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE invites SET expires=1")
    assert client.post("/api/invites/lookup", json={"token": token}).status_code == 404
    assert accept(client, token).status_code == 404


def test_only_the_hash_is_stored(client, db):
    tenant = make_tenant(client, "Hash Clinic")
    token = invite(client, tenant).json()["token"]
    with sqlite3.connect(db) as conn:
        stored = conn.execute("SELECT token_hash FROM invites").fetchone()[0]
        dump = " ".join(str(v) for row in conn.execute("SELECT * FROM audit_log") for v in row)
    assert token not in stored and token not in dump


def test_client_owner_is_confined_to_its_own_client(client):
    a = make_tenant(client, "Clinic A")
    b = make_tenant(client, "Clinic B")
    assert accept(client, invite(client, a).json()["token"]).status_code == 200

    # Own client: content and staff.
    faq = client.post(f"/api/tenants/{a['id']}/faqs", json={
        "question": "When are you open?", "answer": "Nine to five.", "approved": True,
    })
    assert faq.status_code == 201
    staff = client.post(f"/api/tenants/{a['id']}/invites", json={"role": "operator"})
    assert staff.status_code == 201

    # Another client: nothing, and not even confirmation that it exists.
    assert client.get(f"/api/tenants/{b['id']}/knowledge").status_code == 404
    assert client.post(f"/api/tenants/{b['id']}/faqs", json={
        "question": "Hello there?", "answer": "Hi.", "approved": True,
    }).status_code == 404
    assert client.post(f"/api/tenants/{b['id']}/invites", json={"role": "operator"}).status_code == 404

    # Platform-only powers: tools, lines, outbound dialling, creating clients, user admin.
    assert client.post(f"/api/tenants/{a['id']}/lines", json={
        "provider": "vobiz", "number": "+919876543210",
    }).status_code == 403
    assert client.post(f"/api/tenants/{a['id']}/tools", json={
        "name": "lookup_x", "description": "A test tool", "kind": "read",
        "url": "https://example.com/x", "parameters": {"type": "object", "properties": {}},
    }).status_code == 403
    assert client.post(f"/api/tenants/{a['id']}/dial", json={
        "line_id": "x", "to": "+919876543210", "consent_confirmed": True,
    }).status_code == 403
    assert client.post("/api/tenants", json={"name": "New", "greeting": "Hi"}).status_code == 403
    assert client.get("/api/users").status_code == 403
    assert client.get("/api/audit").status_code == 403


def test_client_owner_cannot_mint_owners_or_admins(client):
    a = make_tenant(client, "Clinic A")
    assert accept(client, invite(client, a).json()["token"]).status_code == 200
    assert client.post(f"/api/tenants/{a['id']}/invites", json={"role": "owner"}).status_code == 403
    assert client.post(f"/api/tenants/{a['id']}/invites", json={"role": "admin"}).status_code == 422


def test_staff_invite_gives_a_scoped_staff_account(client):
    a = make_tenant(client, "Clinic A")
    b = make_tenant(client, "Clinic B")
    token = invite(client, a, role="read-only").json()["token"]
    joined = accept(client, token, email="desk@clinic.example", name="Front Desk")
    assert joined.json()["user"]["role"] == "read-only"
    assert [t["name"] for t in client.get("/api/tenants").json()] == ["Clinic A"]
    assert client.get(f"/api/tenants/{b['id']}/knowledge").status_code == 404
    # Read-only staff cannot add content.
    assert client.post(f"/api/tenants/{a['id']}/faqs", json={
        "question": "When are you open?", "answer": "Always.", "approved": True,
    }).status_code == 403


def test_bound_email_weak_password_and_duplicates_are_refused(client):
    a = make_tenant(client, "Clinic A")
    bound = invite(client, a, email="named@clinic.example").json()["token"]
    assert accept(client, bound, email="other@clinic.example").status_code == 422
    assert accept(client, bound, email="named@clinic.example", password="short").status_code in (422,)
    assert accept(client, bound, email="named@clinic.example", password="password1234").status_code == 422

    assert accept(client, bound, email="named@clinic.example").status_code == 200
    client.cookies.clear()
    second = invite(client, a).json()["token"]
    assert accept(client, second, email="named@clinic.example").status_code == 409
    # The refused attempts did not burn the invite.
    assert accept(client, second, email="fresh@clinic.example").status_code == 200


def test_invite_needs_authority_and_is_audited(client):
    a = make_tenant(client, "Clinic A")
    assert client.post(f"/api/tenants/{a['id']}/invites", json={"role": "owner"}).status_code == 401
    token = invite(client, a).json()["token"]
    assert accept(client, token).status_code == 200
    client.cookies.clear()
    actions = [row["action"] for row in client.get("/api/audit", headers=ADMIN).json()]
    assert "invite.created" in actions and "invite.accepted" in actions


def test_existing_platform_setup_still_requires_the_admin_token(client):
    body = {"name": "Platform Owner", "email": "platform@example.com", "password": PASSWORD}
    assert client.post("/api/auth/setup", json=body).status_code == 403
    assert client.post("/api/auth/setup", headers=ADMIN, json=body).status_code == 200


def test_concurrent_accepts_of_one_invite_create_exactly_one_account(client):
    """The atomic claim, not the earlier read, is what stops a raced invite being used twice."""
    from concurrent.futures import ThreadPoolExecutor

    tenant = make_tenant(client, "Race Clinic")
    token = invite(client, tenant).json()["token"]

    def attempt(n):
        return accept(client, token, email=f"racer{n}@clinic.example").status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        codes = list(pool.map(attempt, range(6)))
    assert sorted(codes) == [200] + [404] * 5, codes
    users = client.get("/api/users", headers=ADMIN).json()
    assert len([u for u in users if u["email"].startswith("racer")]) == 1


def test_a_client_account_does_not_close_platform_setup(client):
    """A hospital joining before the platform owner exists must not lock the platform out."""
    tenant = make_tenant(client, "Early Clinic")
    assert accept(client, invite(client, tenant).json()["token"]).status_code == 200
    client.cookies.clear()
    assert client.get("/api/auth/status").json()["setup_required"] is True
    body = {"name": "Platform Owner", "email": "platform@example.com", "password": PASSWORD}
    assert client.post("/api/auth/setup", headers=ADMIN, json=body).status_code == 200
    client.cookies.clear()
    assert client.get("/api/auth/status").json()["setup_required"] is False
