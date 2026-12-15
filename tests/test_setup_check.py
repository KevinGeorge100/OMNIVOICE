"""Setup pre-check (OV-091): step 1 of the guided setup can reject a wrong token without changing anything."""

import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings

TOKEN = "test-administrator-token"
GOOD = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        _env_file=None, database=tmp_path / "check.db", silero_model=tmp_path / "missing.onnx",
        admin_token=TOKEN, public_base_url="https://voice.example.com",
    )
    with TestClient(create_app(settings)) as client:
        yield client


def test_right_token_passes_and_changes_nothing(client):
    assert client.post("/api/auth/setup/check", headers=GOOD).status_code == 204
    assert client.get("/api/auth/status").json()["setup_required"] is True  # no account was created


def test_wrong_or_missing_token_is_refused(client):
    assert client.post("/api/auth/setup/check", headers={"Authorization": "Bearer nope"}).status_code == 403
    assert client.post("/api/auth/setup/check").status_code == 403
    assert client.get("/api/auth/status").json()["setup_required"] is True


def test_check_closes_once_setup_is_done(client):
    body = {"name": "Platform Owner", "email": "owner@example.com", "password": "lantern-orchard-shelf-1"}
    assert client.post("/api/auth/setup", headers=GOOD, json=body).status_code == 200
    assert client.post("/api/auth/setup/check", headers=GOOD).status_code == 409


def test_check_is_rate_limited_like_setup(client):
    bad = {"Authorization": "Bearer nope"}
    codes = [client.post("/api/auth/setup/check", headers=bad).status_code for _ in range(12)]
    assert codes[:10] == [403] * 10
    assert 429 in codes[10:]
    assert client.post("/api/auth/setup/check", headers=GOOD).status_code == 429  # a guesser cannot probe past the limit
