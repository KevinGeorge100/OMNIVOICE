"""Clinic tenant over the HTTP API: creation, doctors, slots, tools and bookings (OV-080)."""
import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings

ADMIN = {"Authorization": "Bearer test-administrator-token"}
SLOT = ("2030-03-08T16:00:00+05:30", "2030-03-08T16:30:00+05:30")


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        _env_file=None, database=tmp_path / "clinic-api.db", silero_model=tmp_path / "missing.onnx",
        admin_token="test-administrator-token", public_base_url="https://voice.example.com",
    )
    with TestClient(create_app(settings)) as client:
        yield client


def make_tenant(client, name, **extra):
    response = client.post("/api/tenants", headers=ADMIN, json={"name": name, "greeting": "Hello", **extra})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_clinic_tenant_end_to_end_over_the_api(client):
    clinic = make_tenant(client, "Clinic", vertical="clinic")
    sales = make_tenant(client, "Sales")
    doctor = client.post(f"/api/tenants/{clinic}/doctors", headers=ADMIN, json={
        "name": "Dr. Asha Menon", "department": "Paediatrics"})
    assert doctor.status_code == 201
    doctor_id = doctor.json()["id"]
    slot = client.post(f"/api/tenants/{clinic}/appointment-slots", headers=ADMIN, json={
        "doctor_id": doctor_id, "start_at": SLOT[0], "end_at": SLOT[1]})
    assert slot.status_code == 201
    duplicate = client.post(f"/api/tenants/{clinic}/appointment-slots", headers=ADMIN, json={
        "doctor_id": doctor_id, "start_at": SLOT[0], "end_at": SLOT[1]})
    assert duplicate.status_code == 409
    assert client.get(f"/api/tenants/{clinic}/doctors", headers=ADMIN).json()[0]["name"] == "Dr. Asha Menon"
    assert client.get(f"/api/tenants/{clinic}/appointments", headers=ADMIN).json() == []
    assert client.get(f"/api/tenants/{clinic}/bookings", headers=ADMIN).json() == []
    # another tenant cannot attach slots to this clinic's doctor, and sees none of its data
    cross = client.post(f"/api/tenants/{sales}/appointment-slots", headers=ADMIN, json={
        "doctor_id": doctor_id, "start_at": SLOT[0], "end_at": SLOT[1]})
    assert cross.status_code == 404
    assert client.get(f"/api/tenants/{sales}/doctors", headers=ADMIN).json() == []
    assert client.get(f"/api/tenants/{sales}/bookings", headers=ADMIN).json() == []


def test_unknown_vertical_is_rejected(client):
    bad = client.post("/api/tenants", headers=ADMIN, json={"name": "X", "greeting": "Hi", "vertical": "bank"})
    assert bad.status_code == 422


def test_clinic_endpoints_require_authentication(client):
    clinic = make_tenant(client, "Clinic", vertical="clinic")
    assert client.get(f"/api/tenants/{clinic}/doctors").status_code in (401, 403)
    assert client.post(f"/api/tenants/{clinic}/doctors", json={"name": "A", "department": "B"}).status_code in (401, 403)
