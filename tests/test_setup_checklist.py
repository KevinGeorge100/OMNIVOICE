"""Setup checklist support (OV-089): slot counts, tenant-scoped and free of patient data."""

import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings

ADMIN = {"Authorization": "Bearer test-administrator-token"}


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        _env_file=None, database=tmp_path / "setup.db", silero_model=tmp_path / "missing.onnx",
        admin_token="test-administrator-token", public_base_url="https://voice.example.com",
    )
    with TestClient(create_app(settings)) as client:
        yield client


def clinic(client, name):
    body = {"name": name, "greeting": "Hello", "vertical": "clinic"}
    return client.post("/api/tenants", headers=ADMIN, json=body).json()


def test_slot_summary_counts_and_carries_no_patient_data(client):
    tenant = clinic(client, "Sunrise Clinic")
    url = f"/api/tenants/{tenant['id']}/appointment-slots"
    assert client.get(url, headers=ADMIN).json() == {"available": 0, "booked": 0}
    doctor = client.post(f"/api/tenants/{tenant['id']}/doctors", headers=ADMIN, json={
        "name": "Dr. Asha Menon", "department": "Paediatrics",
    }).json()
    for hour in (10, 11):
        assert client.post(url, headers=ADMIN, json={
            "doctor_id": doctor["id"], "start_at": f"2030-01-07T{hour}:00:00+05:30",
            "end_at": f"2030-01-07T{hour}:30:00+05:30",
        }).status_code == 201
    summary = client.get(url, headers=ADMIN).json()
    assert summary == {"available": 2, "booked": 0}


def test_slot_summary_is_tenant_scoped(client):
    a = clinic(client, "Clinic A")
    b = clinic(client, "Clinic B")
    key_a = {"Authorization": "Bearer " + a["api_token"]}
    assert client.get(f"/api/tenants/{a['id']}/appointment-slots", headers=key_a).status_code == 200
    assert client.get(f"/api/tenants/{b['id']}/appointment-slots", headers=key_a).status_code == 404
    assert client.get(f"/api/tenants/{a['id']}/appointment-slots").status_code == 401
