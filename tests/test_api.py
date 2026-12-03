import base64
import hashlib
import hmac

import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        _env_file=None,
        database=tmp_path / "api.db",
        silero_model=tmp_path / "missing.onnx",
        admin_token="test-administrator-token",
        public_base_url="https://voice.example.com",
        twilio_auth_token="test-twilio-secret",
    )
    with TestClient(create_app(settings)) as client:
        yield client


ADMIN = {"Authorization": "Bearer test-administrator-token"}


def test_account_setup_login_status_and_logout(client):
    status = client.get("/api/auth/status")
    assert status.status_code == 200
    assert status.json()["setup_required"] is True
    setup = client.post("/api/auth/setup", headers=ADMIN, json={
        "name": "Kevin Operator",
        "email": "kevin@example.com",
        "password": "secure-passphrase",
    })
    assert setup.status_code == 200
    assert setup.json()["user"]["role"] == "owner"
    assert "omni_session" in setup.cookies
    assert client.get("/api/auth/status").json()["authenticated"] is True
    assert client.get("/api/tenants").status_code == 200
    assert client.post("/api/auth/setup", headers=ADMIN, json={
        "name": "Second Owner",
        "email": "second@example.com",
        "password": "another-passphrase",
    }).status_code == 409
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/status").json()["authenticated"] is False
    assert client.post("/api/auth/login", json={
        "email": "wrong@example.com",
        "password": "secure-passphrase",
    }).status_code == 401
    login = client.post("/api/auth/login", json={
        "email": "KEVIN@example.com",
        "password": "secure-passphrase",
        "remember": True,
    })
    assert login.status_code == 200
    assert login.json()["authenticated"] is True
    assert client.get("/api/tenants").status_code == 200


def _session_cookie_header(response):
    return next(
        value for name, value in response.headers.multi_items()
        if name.lower() == "set-cookie" and value.startswith("omni_session=")
    ).lower()


def _setup_payload(email="owner@example.com"):
    return {"name": "Cookie Owner", "email": email, "password": "secure-passphrase"}


def test_session_cookie_is_httponly_and_plain_http_is_not_secure(client):
    setup = client.post("/api/auth/setup", headers=ADMIN, json=_setup_payload())
    header = _session_cookie_header(setup)
    assert "httponly" in header and "samesite=lax" in header
    assert "secure" not in header.replace("samesite", "")


def test_session_cookie_secure_when_request_is_https_via_proxy(client):
    response = client.post(
        "/api/auth/setup", json=_setup_payload(), headers={**ADMIN, "X-Forwarded-Proto": "https"},
    )
    assert response.status_code == 200
    assert "; secure" in _session_cookie_header(response)


@pytest.mark.parametrize(
    ("mode", "expected"), [("true", True), ("false", False)],
)
def test_cookie_secure_setting_overrides_auto_detection(tmp_path, mode, expected):
    settings = Settings(
        _env_file=None, database=tmp_path / "cookie.db", admin_token="t", cookie_secure=mode,
    )
    with TestClient(create_app(settings)) as forced:
        headers = {"Authorization": "Bearer t"} | ({"X-Forwarded-Proto": "https"} if mode == "false" else {})
        response = forced.post("/api/auth/setup", json=_setup_payload(), headers=headers)
        assert response.status_code == 200
        assert ("; secure" in _session_cookie_header(response)) is expected


def test_logout_expires_cookie_with_matching_attributes(client):
    client.post("/api/auth/setup", headers=ADMIN, json=_setup_payload())
    response = client.post("/api/auth/logout", headers={"X-Forwarded-Proto": "https"})
    header = _session_cookie_header(response)
    assert "max-age=0" in header and "httponly" in header and "; secure" in header


def test_setup_requires_administrator_token(client):
    anonymous = client.post("/api/auth/setup", json=_setup_payload())
    assert anonymous.status_code == 403
    wrong = client.post(
        "/api/auth/setup", json=_setup_payload(), headers={"Authorization": "Bearer wrong"},
    )
    assert wrong.status_code == 403
    assert client.get("/api/auth/status").json()["setup_required"] is True
    assert client.post("/api/auth/setup", json=_setup_payload(), headers=ADMIN).status_code == 200


def test_valid_session_cookie_wins_over_placeholder_bearer(client):
    client.post("/api/auth/setup", json=_setup_payload(), headers=ADMIN)
    placeholder = {"Authorization": "Bearer __omnivoice_cookie__"}
    assert client.get("/api/tenants", headers=placeholder).status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/tenants", headers=placeholder).status_code == 401


def test_login_is_rate_limited(client):
    client.post("/api/auth/setup", json=_setup_payload(), headers=ADMIN)
    client.post("/api/auth/logout")
    codes = [
        client.post(
            "/api/auth/login", json={"email": "owner@example.com", "password": "wrong-password"},
        ).status_code
        for _ in range(12)
    ]
    assert codes[:10] == [401] * 10
    assert 429 in codes[10:]


def create(client, name):
    result = client.post("/api/tenants", headers=ADMIN, json={"name": name, "greeting": "Test greeting"})
    assert result.status_code == 201
    return result.json()


def test_console_and_readiness_are_honest_without_credentials(client):
    assert client.get("/").status_code == 200
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 503
    assert client.get("/api/tenants").status_code == 401
    assert "SILERO_MODEL" in client.get("/api/status", headers=ADMIN).json()["missing"]


def test_tenant_keys_cannot_access_other_tenants_or_create_tenants(client):
    a, b = create(client, "A"), create(client, "B")
    headers = {"Authorization": "Bearer " + a["api_token"]}
    assert len(client.get("/api/tenants", headers=headers).json()) == 1
    assert client.get(f"/api/tenants/{b['id']}/knowledge", headers=headers).status_code == 404
    assert (
        client.post("/api/tenants", headers=headers, json={"name": "C", "greeting": "Hi"}).status_code == 403
    )


def test_sales_fixture_entry_is_tenant_scoped_and_bounded(client):
    a, b = create(client, "Sales A"), create(client, "Sales B")
    auth = {"Authorization": "Bearer " + a["api_token"]}
    prefix = f"/api/tenants/{a['id']}"
    lead = {"name": "Arun", "identifier": "+910000000001"}
    assert client.post(prefix + "/leads", headers=auth, json=lead).status_code == 201
    assert client.post(prefix + "/leads", headers=auth, json=lead).status_code == 409
    assert client.post(prefix + "/leads", headers=auth, json={
        **lead, "notes": "x" * 241,
    }).status_code == 422
    assert client.post(f"/api/tenants/{b['id']}/leads", headers=auth, json=lead).status_code == 404
    slot = {"start_at": "2030-03-08T16:00:00+05:30", "end_at": "2030-03-08T16:30:00+05:30"}
    assert client.post(prefix + "/demo-slots", headers=auth, json=slot).status_code == 201
    assert client.post(prefix + "/demo-slots", headers=auth, json={
        **slot, "end_at": "2030-03-08T15:00:00+05:30",
    }).status_code == 422
    assert client.post(f"/api/tenants/{b['id']}/demo-slots", headers=auth, json=slot).status_code == 404
    listed = client.get(prefix + "/tools", headers=auth).json()
    assert {"lookup_lead", "check_demo_slots", "schedule_demo", "create_followup"} <= {
        tool["name"] for tool in listed
    }
    assert client.get(prefix + "/bookings", headers=auth).json() == []
    assert client.get(f"/api/tenants/{b['id']}/bookings", headers=auth).status_code == 404


def test_document_ingestion_and_deletion(client):
    tenant = create(client, "Ingestion test")
    prefix = f"/api/tenants/{tenant['id']}"
    response = client.post(
        prefix + "/documents",
        headers=ADMIN,
        files={"file": ("manual.txt", b"Test-only office hours are 9 to 5", "text/plain")},
    )
    assert response.status_code == 201
    items = client.get(prefix + "/knowledge", headers=ADMIN).json()
    assert items[0]["title"] == "manual.txt"
    assert client.delete(prefix + "/knowledge/" + items[0]["id"], headers=ADMIN).status_code == 200
    assert client.get(prefix + "/knowledge", headers=ADMIN).json() == []


def test_invalid_document_does_not_create_knowledge(client):
    tenant = create(client, "Invalid ingestion")
    prefix = f"/api/tenants/{tenant['id']}"
    assert (
        client.post(
            prefix + "/documents",
            headers=ADMIN,
            files={"file": ("bad.exe", b"no", "application/octet-stream")},
        ).status_code
        == 422
    )
    assert client.get(prefix + "/knowledge", headers=ADMIN).json() == []


def test_outbound_is_disabled_and_does_not_call_provider(client):
    tenant = create(client, "Outbound test")
    assert (
        client.post(
            f"/api/tenants/{tenant['id']}/dial",
            headers=ADMIN,
            json={"line_id": "x", "to": "+919876543210", "consent_confirmed": True},
        ).status_code
        == 409
    )


def test_twilio_signature_and_escaped_stream_parameters(client):
    tenant = create(client, "Twilio test")
    line = client.post(
        f"/api/tenants/{tenant['id']}/lines",
        headers=ADMIN,
        json={"provider": "twilio", "number": "+12025550101"},
    ).json()
    path = "/telephony/twilio/" + line["id"]
    assert client.post(path, data={"CallSid": "CA123"}).status_code == 403
    signed = "https://voice.example.com" + path + "CallSidCA123"
    signature = base64.b64encode(
        hmac.new(b"test-twilio-secret", signed.encode(), hashlib.sha1).digest()
    ).decode()
    response = client.post(path, data={"CallSid": "CA123"}, headers={"X-Twilio-Signature": signature})
    assert response.status_code == 200
    assert "<Connect><Stream" in response.text


def test_websocket_rejects_missing_authentication(client):
    with client.websocket_connect("/ws/twilio") as ws:
        ws.send_json(
            {
                "event": "start",
                "start": {
                    "streamSid": "MZtest",
                    "mediaFormat": {"sampleRate": 8000, "channels": 1, "encoding": "audio/x-mulaw"},
                },
            }
        )
        result = ws.receive()
        assert result["type"] == "websocket.close"
        assert result["code"] == 1008


def test_carrier_connection_endpoints_twilio_and_exotel(client):
    tenant = create(client, "Carrier connection test")
    prefix = f"/api/tenants/{tenant['id']}"

    # Twilio line returns correct HTTP webhook URL
    t_line = client.post(
        prefix + "/lines",
        headers=ADMIN,
        json={"provider": "twilio", "number": "+12025550101"},
    ).json()
    t_conn = client.get(prefix + f"/lines/{t_line['id']}/connection", headers=ADMIN).json()
    assert t_conn["provider"] == "twilio"
    assert t_conn["webhook_url"] == f"https://voice.example.com/telephony/twilio/{t_line['id']}"
    assert "/api/webhooks/" not in t_conn["webhook_url"]

    # Exotel line returns correct WebSocket stream URL with stream secret
    e_line = client.post(
        prefix + "/lines",
        headers=ADMIN,
        json={"provider": "exotel", "number": "+918012345678"},
    ).json()
    e_conn = client.get(prefix + f"/lines/{e_line['id']}/connection", headers=ADMIN).json()
    assert e_conn["provider"] == "exotel"
    assert e_conn["stream_url"].startswith(f"wss://voice.example.com/ws/exotel/{e_line['id']}/")
    assert "/api/webhooks/" not in e_conn["stream_url"]


def test_carrier_connection_tenant_isolation_and_missing_url(tmp_path):
    # Test unconfigured public_base_url returns 409
    settings_no_base = Settings(
        _env_file=None,
        database=tmp_path / "no_base.db",
        admin_token="test-token",
        public_base_url="",
    )
    with TestClient(create_app(settings_no_base)) as unconfigured_client:
        auth = {"Authorization": "Bearer test-token"}
        t = unconfigured_client.post(
            "/api/tenants", headers=auth, json={"name": "No Base", "greeting": "Hi"}
        ).json()
        line = unconfigured_client.post(
            f"/api/tenants/{t['id']}/lines",
            headers=auth,
            json={"provider": "twilio", "number": "+12025550199"},
        ).json()
        resp = unconfigured_client.get(
            f"/api/tenants/{t['id']}/lines/{line['id']}/connection", headers=auth
        )
        assert resp.status_code == 409
        assert "OMNI_PUBLIC_BASE_URL" in resp.json()["detail"]

    # Test tenant isolation: Tenant B cannot access Tenant A's connection details
    settings_configured = Settings(
        _env_file=None,
        database=tmp_path / "isolation.db",
        admin_token="test-token",
        public_base_url="https://voice.example.com",
    )
    with TestClient(create_app(settings_configured)) as isolation_client:
        auth = {"Authorization": "Bearer test-token"}
        t_a = isolation_client.post(
            "/api/tenants", headers=auth, json={"name": "Tenant A", "greeting": "Hi"}
        ).json()
        t_b = isolation_client.post(
            "/api/tenants", headers=auth, json={"name": "Tenant B", "greeting": "Hi"}
        ).json()
        line_a = isolation_client.post(
            f"/api/tenants/{t_a['id']}/lines",
            headers={"Authorization": f"Bearer {t_a['api_token']}"},
            json={"provider": "twilio", "number": "+12025550111"},
        ).json()

        # Tenant B accessing Tenant A's line connection returns 404
        b_headers = {"Authorization": f"Bearer {t_b['api_token']}"}
        resp = isolation_client.get(
            f"/api/tenants/{t_b['id']}/lines/{line_a['id']}/connection", headers=b_headers
        )
        assert resp.status_code == 404

