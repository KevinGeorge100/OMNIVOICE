"""Role-based access control (OV-038): owner / admin / operator / read-only.

Evidence class: automated API tests against an in-process app and a temporary SQLite database.
"""
import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings

ADMIN = {"Authorization": "Bearer test-administrator-token"}
PASSWORD = "secure-passphrase"
SLOT = {"start_at": "2030-03-08T16:00:00+05:30", "end_at": "2030-03-08T16:30:00+05:30"}
LEAD = {"name": "Arun", "identifier": "+910000000001"}
FAQ = {"question": "Where are you?", "answer": "In Pune."}
LINE = {"provider": "vobiz", "number": "+912200000001"}


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        _env_file=None,
        database=tmp_path / "rbac.db",
        silero_model=tmp_path / "missing.onnx",
        admin_token="test-administrator-token",
        public_base_url="https://voice.example.com",
    )
    with TestClient(create_app(settings)) as client:
        yield client


def sign_in(client, email):
    client.cookies.clear()
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text


def use_cookie(client, value):
    """Replay a previously issued session cookie (same domain as the server sets it for)."""
    client.cookies.clear()
    client.cookies.set("omni_session", value, domain="testserver.local")


def make_tenant(client, name):
    result = client.post("/api/tenants", headers=ADMIN, json={"name": name, "greeting": "Hello there"})
    assert result.status_code == 201
    return result.json()


@pytest.fixture
def org(client):
    """Owner account plus two tenants and one user of each role."""
    assert client.post("/api/auth/setup", headers=ADMIN, json={
        "name": "Owner", "email": "owner@example.com", "password": PASSWORD,
    }).status_code == 200
    tenant_a, tenant_b = make_tenant(client, "Clinic A"), make_tenant(client, "Clinic B")

    def add(role, email, tenants):
        body = {"name": role.title(), "email": email, "password": PASSWORD, "role": role,
                "tenant_ids": tenants}
        response = client.post("/api/users", json=body)  # owner session cookie
        assert response.status_code == 201, response.text
        return response.json()

    users = {
        "admin": add("admin", "admin@example.com", []),
        "operator": add("operator", "operator@example.com", [tenant_a["id"]]),
        "readonly": add("read-only", "readonly@example.com", [tenant_a["id"]]),
    }
    return {"a": tenant_a, "b": tenant_b, "users": users}


# --- member management is owner-only -------------------------------------------------------

def test_only_owner_or_server_admin_token_can_manage_members(client, org):
    assert client.get("/api/users").status_code == 200  # owner cookie from setup
    assert client.get("/api/users", headers=ADMIN).status_code == 200
    for email in ("admin@example.com", "operator@example.com", "readonly@example.com"):
        sign_in(client, email)
        assert client.get("/api/users").status_code == 403, email
        assert client.post("/api/users", json={
            "name": "Nope Nope", "email": "x@example.com", "password": PASSWORD,
            "role": "admin", "tenant_ids": [],
        }).status_code == 403
    tenant_token = {"Authorization": "Bearer " + org["a"]["api_token"]}
    assert client.get("/api/users", headers=tenant_token).status_code == 403


def test_user_listing_never_exposes_password_material(client, org):
    listing = client.get("/api/users", headers=ADMIN).json()
    assert {user["role"] for user in listing} == {"owner", "admin", "operator", "read-only"}
    assert all("password" not in key for user in listing for key in user)
    operator = next(user for user in listing if user["role"] == "operator")
    assert operator["tenant_ids"] == [org["a"]["id"]]


def test_member_creation_validation(client, org):
    base = {"name": "Someone", "password": PASSWORD}
    assert client.post("/api/users", json={**base, "email": "operator@example.com", "role": "admin"}
                       ).status_code == 409
    assert client.post("/api/users", json={**base, "email": "n1@example.com", "role": "operator",
                                           "tenant_ids": []}).status_code == 422
    assert client.post("/api/users", json={**base, "email": "n2@example.com", "role": "operator",
                                           "tenant_ids": ["missing"]}).status_code == 422
    assert client.post("/api/users", json={**base, "email": "n3@example.com", "role": "admin",
                                           "tenant_ids": [org["a"]["id"]]}).status_code == 422
    assert client.post("/api/users", json={**base, "email": "n4@example.com", "role": "owner",
                                           "tenant_ids": []}).status_code == 422
    assert client.post("/api/users", json={**base, "email": "n5@example.com", "role": "admin",
                                           "password": "short"}).status_code == 422


# --- tenant scoping ---------------------------------------------------------------------------

def test_members_see_only_their_tenants(client, org):
    for email in ("operator@example.com", "readonly@example.com"):
        sign_in(client, email)
        assert [t["id"] for t in client.get("/api/tenants").json()] == [org["a"]["id"]]
        assert client.get("/api/tenants/" + org["a"]["id"]).status_code == 200
        assert client.get("/api/tenants/" + org["b"]["id"]).status_code == 404
        assert client.get(f"/api/tenants/{org['b']['id']}/bookings").status_code == 404
        assert client.get("/api/status").status_code == 200
    sign_in(client, "admin@example.com")
    assert {t["id"] for t in client.get("/api/tenants").json()} == {org["a"]["id"], org["b"]["id"]}


# --- role enforcement -------------------------------------------------------------------------

def test_read_only_can_read_but_not_write(client, org):
    sign_in(client, "readonly@example.com")
    base = "/api/tenants/" + org["a"]["id"]
    for path in ("/calls", "/bookings", "/analytics", "/actions", "/knowledge", "/lines", "/tools"):
        assert client.get(base + path).status_code == 200, path
    assert client.post(base + "/leads", json=LEAD).status_code == 403
    assert client.post(base + "/demo-slots", json=SLOT).status_code == 403
    assert client.post(base + "/faqs", json=FAQ).status_code == 403
    assert client.post(base + "/lines", json=LINE).status_code == 403
    assert client.delete(base + "/knowledge/anything").status_code == 403
    assert client.post(base + "/dial", json={"line_id": "x", "to": "+919999999999",
                                             "consent_confirmed": True}).status_code == 403
    assert client.get(base + "/lines/anything/connection").status_code == 403
    assert client.post("/api/tenants", json={"name": "T", "greeting": "Hello"}).status_code == 403


def test_operator_manages_operational_data_only(client, org):
    sign_in(client, "operator@example.com")
    base = "/api/tenants/" + org["a"]["id"]
    assert client.post(base + "/leads", json=LEAD).status_code == 201
    assert client.post(base + "/demo-slots", json=SLOT).status_code == 201
    assert client.post(base + "/faqs", json=FAQ).status_code == 403
    assert client.post(base + "/lines", json=LINE).status_code == 403
    assert client.get(base + "/lines/anything/connection").status_code == 403
    assert client.post(base + "/dial", json={"line_id": "x", "to": "+919999999999",
                                             "consent_confirmed": True}).status_code == 403
    assert client.post("/api/tenants", json={"name": "T", "greeting": "Hello"}).status_code == 403
    other = "/api/tenants/" + org["b"]["id"]
    assert client.post(other + "/leads", json=LEAD).status_code == 404


def test_admin_role_configures_but_does_not_manage_members(client, org):
    sign_in(client, "admin@example.com")
    base = "/api/tenants/" + org["b"]["id"]
    assert client.post(base + "/faqs", json=FAQ).status_code == 201
    assert client.post(base + "/lines", json=LINE).status_code in (201, 409)
    assert client.post("/api/tenants", json={"name": "T", "greeting": "Hello"}).status_code == 201
    assert client.get("/api/users").status_code == 403


def test_tenant_api_token_keeps_full_access_to_its_own_tenant(client, org):
    headers = {"Authorization": "Bearer " + org["a"]["api_token"]}
    base = "/api/tenants/" + org["a"]["id"]
    assert client.post(base + "/faqs", headers=headers, json=FAQ).status_code == 201
    assert client.post(base + "/leads", headers=headers, json=LEAD).status_code == 201
    assert client.get("/api/tenants/" + org["b"]["id"], headers=headers).status_code == 404


# --- changes take effect immediately -------------------------------------------------------

def test_role_change_applies_to_an_existing_session(client, org):
    sign_in(client, "operator@example.com")
    base = "/api/tenants/" + org["a"]["id"]
    assert client.post(base + "/leads", json=LEAD).status_code == 201
    operator_cookie = client.cookies.get("omni_session")
    sign_in(client, "owner@example.com")
    changed = client.patch("/api/users/" + org["users"]["operator"]["id"], json={"role": "read-only"})
    assert changed.status_code == 200 and changed.json()["role"] == "read-only"
    use_cookie(client, operator_cookie)
    assert client.post(base + "/leads", json={**LEAD, "identifier": "+910000000002"}).status_code == 403
    assert client.get(base + "/bookings").status_code == 200


def test_tenant_reassignment_applies_immediately(client, org):
    sign_in(client, "owner@example.com")
    uid = org["users"]["readonly"]["id"]
    assert client.patch("/api/users/" + uid, json={"tenant_ids": [org["b"]["id"]]}).status_code == 200
    sign_in(client, "readonly@example.com")
    assert [t["id"] for t in client.get("/api/tenants").json()] == [org["b"]["id"]]
    assert client.get("/api/tenants/" + org["a"]["id"]).status_code == 404


def test_promotion_to_admin_clears_memberships(client, org):
    uid = org["users"]["operator"]["id"]
    updated = client.patch("/api/users/" + uid, json={"role": "admin"}).json()
    assert updated["role"] == "admin" and updated["tenant_ids"] == []
    sign_in(client, "operator@example.com")
    assert {t["id"] for t in client.get("/api/tenants").json()} == {org["a"]["id"], org["b"]["id"]}


def test_delete_and_password_reset_revoke_sessions(client, org):
    sign_in(client, "readonly@example.com")
    cookie = client.cookies.get("omni_session")
    sign_in(client, "owner@example.com")
    uid = org["users"]["readonly"]["id"]
    assert client.patch("/api/users/" + uid, json={"password": "a-brand-new-passphrase"}).status_code == 200
    use_cookie(client, cookie)
    assert client.get("/api/tenants").status_code == 401
    assert client.post("/api/auth/login", json={
        "email": "readonly@example.com", "password": "a-brand-new-passphrase"}).status_code == 200
    cookie = client.cookies.get("omni_session")
    sign_in(client, "owner@example.com")
    assert client.delete("/api/users/" + uid).status_code == 204
    use_cookie(client, cookie)
    assert client.get("/api/tenants").status_code == 401
    assert client.post("/api/auth/login", json={
        "email": "readonly@example.com", "password": "a-brand-new-passphrase"}).status_code == 401


def test_owner_account_cannot_be_modified_or_deleted_through_the_api(client, org):
    owner = next(u for u in client.get("/api/users").json() if u["role"] == "owner")
    assert client.patch("/api/users/" + owner["id"], json={"role": "read-only"}).status_code == 403
    assert client.delete("/api/users/" + owner["id"]).status_code == 403
    assert client.patch("/api/users/missing", json={"role": "admin"}).status_code == 404
    assert client.delete("/api/users/missing").status_code == 404
