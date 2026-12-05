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


# --- CSRF: cookie-authenticated writes must be same-origin ---------------------------------

def test_cross_origin_cookie_writes_are_blocked(client, org):
    base = "/api/tenants/" + org["a"]["id"]
    evil = {"Origin": "https://evil.example"}
    assert client.post(base + "/leads", json=LEAD, headers=evil).status_code == 403
    assert client.post(base + "/leads", json=LEAD, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.post(base + "/leads", json=LEAD, headers={"Origin": "null"}).status_code == 403
    assert client.post("/api/auth/logout", headers=evil).status_code == 403
    assert client.post("/api/users", headers=evil, json={
        "name": "Mallory", "email": "m@example.com", "password": PASSWORD, "role": "admin",
        "tenant_ids": []}).status_code == 403
    assert client.get("/api/users", headers=evil).status_code == 200  # reads are not state-changing
    assert [u["email"] for u in client.get("/api/users").json()].count("m@example.com") == 0


def test_same_origin_and_non_browser_writes_still_work(client, org):
    base = "/api/tenants/" + org["a"]["id"]
    assert client.post(base + "/leads", json=LEAD, headers={"Origin": "http://testserver"}).status_code == 201
    assert client.post(base + "/leads", json={**LEAD, "identifier": "+910000000002"},
                       headers={"Origin": "https://voice.example.com",
                                "X-Forwarded-Host": "voice.example.com"}).status_code == 201
    assert client.post(base + "/leads", json={**LEAD, "identifier": "+910000000003"},
                       headers={"Sec-Fetch-Site": "same-origin"}).status_code == 201
    assert client.post(base + "/leads", json={**LEAD, "identifier": "+910000000004"}).status_code == 201


def test_bearer_requests_are_exempt_from_the_origin_check(client, org):
    headers = {**ADMIN, "Origin": "https://automation.example"}
    assert client.post("/api/tenants/" + org["a"]["id"] + "/leads", json=LEAD, headers=headers).status_code == 201
    client.cookies.clear()
    assert client.post("/api/auth/login", headers={"Origin": "https://evil.example"},
                       json={"email": "owner@example.com", "password": PASSWORD}).status_code == 403


# --- expired sessions are purged periodically ---------------------------------------------

def test_expired_sessions_are_purged_in_the_background(tmp_path):
    import sqlite3
    import time

    database = tmp_path / "purge.db"
    settings = Settings(
        _env_file=None, database=database, silero_model=tmp_path / "missing.onnx",
        admin_token="test-administrator-token", session_purge_interval_seconds=1,
    )
    with TestClient(create_app(settings)) as app_client:
        assert app_client.post("/api/auth/setup", headers=ADMIN, json={
            "name": "Owner", "email": "owner@example.com", "password": PASSWORD}).status_code == 200
        with sqlite3.connect(database, timeout=10) as connection:
            user_id = connection.execute("SELECT id FROM users").fetchone()[0]
            connection.execute(
                "INSERT INTO sessions VALUES ('old','%s','stalehash',?,?)" % user_id,
                (time.time() - 10, time.time() - 100),
            )
        deadline = time.time() + 6
        remaining = 1
        while remaining and time.time() < deadline:
            time.sleep(0.3)
            with sqlite3.connect(database, timeout=10) as connection:
                remaining = connection.execute("SELECT COUNT(*) FROM sessions WHERE id='old'").fetchone()[0]
        assert remaining == 0
        assert app_client.get("/api/auth/status").json()["authenticated"] is True  # live session kept


# --- review follow-ups ------------------------------------------------------------------------

def test_origin_check_accepts_public_url_case_and_default_ports(client, org):
    base = "/api/tenants/" + org["a"]["id"]
    for index, origin in enumerate(("https://voice.example.com", "HTTP://TESTSERVER", "http://testserver:80")):
        response = client.post(base + "/leads", json={**LEAD, "identifier": f"+91000000010{index}"},
                               headers={"Origin": origin})
        assert response.status_code == 201, origin
    assert client.post(base + "/leads", json=LEAD,
                       headers={"Origin": "https://voice.example.com.evil.example"}).status_code == 403


def test_admin_patch_with_tenant_ids_is_rejected_like_create(client, org):
    uid = org["users"]["admin"]["id"]
    assert client.patch("/api/users/" + uid, json={"tenant_ids": [org["a"]["id"]]}).status_code == 422
    assert client.patch("/api/users/" + uid, json={"tenant_ids": []}).status_code == 200


def test_empty_bearer_header_falls_back_to_the_session_cookie(client, org):
    assert client.get("/api/tenants", headers={"Authorization": "Bearer "}).status_code == 200


def test_event_stream_ends_when_the_session_is_revoked(tmp_path):
    import sqlite3
    import threading
    import time

    database = tmp_path / "events.db"
    settings = Settings(
        _env_file=None, database=database, silero_model=tmp_path / "missing.onnx",
        admin_token="test-administrator-token", event_recheck_seconds=0.2,
    )
    with TestClient(create_app(settings)) as app_client:
        assert app_client.post("/api/auth/setup", headers=ADMIN, json={
            "name": "Owner", "email": "owner@example.com", "password": PASSWORD}).status_code == 200
        tenant = make_tenant(app_client, "Clinic")
        assert app_client.post("/api/users", json={
            "name": "Viewer", "email": "viewer@example.com", "password": PASSWORD,
            "role": "read-only", "tenant_ids": [tenant["id"]]}).status_code == 201
        sign_in(app_client, "viewer@example.com")

        def revoke():
            time.sleep(0.8)
            with sqlite3.connect(database, timeout=10) as connection:
                connection.execute(
                    "DELETE FROM sessions WHERE user_id=(SELECT id FROM users WHERE email='viewer@example.com')")

        result = {}

        def read_stream():
            # TestClient runs a streaming response to completion, so this call returns only
            # once the server has closed the stream.
            result["status"] = app_client.get(f"/api/tenants/{tenant['id']}/events").status_code

        threading.Thread(target=revoke, daemon=True).start()
        reader = threading.Thread(target=read_stream, daemon=True)
        reader.start()
        reader.join(timeout=15)
        assert not reader.is_alive(), "event stream stayed open after the session was revoked"
        assert result["status"] == 200


def test_tool_endpoints_and_secrets_are_hidden_below_admin(client, org):
    import json
    import sqlite3

    config = {
        "name": "crm_lookup", "description": "Look up a customer", "kind": "read",
        "url": "https://internal.example.com/secret-path", "parameters": {"type": "object"},
        "auth_env": "OMNI_TOOL_CRM_KEY", "confirmation_template": "",
    }
    connection = sqlite3.connect(client.app.state.services.store.path)
    connection.execute("INSERT INTO tools VALUES (?,?,?)", (org["a"]["id"], "crm_lookup", json.dumps(config)))
    connection.commit()
    connection.close()
    path = f"/api/tenants/{org['a']['id']}/tools"

    def crm(response):
        return next(t for t in response.json() if t["name"] == "crm_lookup")

    for email in ("operator@example.com", "readonly@example.com"):
        sign_in(client, email)
        response = client.get(path)
        assert response.status_code == 200
        assert "secret-path" not in response.text and "OMNI_TOOL_CRM_KEY" not in response.text
        assert crm(response)["description"] == "Look up a customer"  # name/description stay visible
    sign_in(client, "admin@example.com")
    assert crm(client.get(path))["url"] == config["url"]
    client.cookies.clear()
    tenant_token = {"Authorization": f"Bearer {org['a']['api_token']}"}
    assert crm(client.get(path, headers=tenant_token))["auth_env"] == "OMNI_TOOL_CRM_KEY"
