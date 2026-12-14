"""SYNTHETIC / NON-PSTN: a clinic call through the real Vobiz webhook and media websocket (OV-081).

Real FastAPI routes, real session, tool registry, ActionEngine and database. Only the language model
and speech are scripted. No carrier, provider or network is used.
"""
import json
import sqlite3
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from omnivoice.app import create_app
from omnivoice.config import Settings
from omnivoice.emergency import URGENT_REPLY
from omnivoice.session import CallSession
from omnivoice.vobiz_callers import PendingVobizCallers, caller_reference

ADMIN = {"Authorization": "Bearer synthetic-admin-token"}
DAY = "2030-03-08"
NUMBER = "+919000000002"


def test_caller_reference_is_stable_keyed_tenant_scoped_and_not_the_number():
    secret = b"k" * 32
    ref = caller_reference(secret, "tenant-a", NUMBER)
    assert ref == caller_reference(secret, "tenant-a", "09000000002")  # same last ten digits
    assert ref != caller_reference(secret, "tenant-b", NUMBER)
    assert ref != caller_reference(b"z" * 32, "tenant-a", NUMBER)
    assert ref.startswith("cid:") and "9000000002" not in ref
    assert caller_reference(secret, "tenant-a", "123") is None


def test_pending_callers_return_masked_value_and_reference_once():
    pending = PendingVobizCallers()
    pending.remember("line", "call", NUMBER, "cid:abc")
    assert pending.take_identity("line", "call") == ("••••0002", "cid:abc")
    assert pending.take_identity("line", "call") is None
    pending.remember("line", "call2", NUMBER)
    assert pending.take("line", "call2") == "••••0002"


@pytest.fixture
def client(tmp_path, monkeypatch):
    settings = Settings(
        _env_file=None, database=tmp_path / "e2e.db", silero_model=tmp_path / "missing.onnx",
        admin_token="synthetic-admin-token", public_base_url="https://voice.example.test",
    )
    monkeypatch.setattr(Settings, "missing_voice_settings", lambda self: [])
    app = create_app(settings)
    with TestClient(app) as test_client:
        app.state.services.vad = SimpleNamespace(session=lambda: SimpleNamespace())
        yield test_client


def start(ws, call_id):
    ws.send_json({"event": "start", "start": {
        "callId": call_id, "streamId": "stream", "tracks": ["inbound"],
        "mediaFormat": {"encoding": "audio/x-mulaw", "sampleRate": 8000},
    }})


def test_clinic_caller_books_then_finds_and_cancels_with_caller_id(client, monkeypatch):
    clinic = client.post("/api/tenants", headers=ADMIN, json={
        "name": "Synthetic Clinic", "greeting": "Hello", "vertical": "clinic"}).json()
    prefix = f"/api/tenants/{clinic['id']}"
    line = client.post(prefix + "/lines", headers=ADMIN, json={"provider": "vobiz", "number": "+919000000001"}).json()
    secret = client.get(prefix + f"/lines/{line['id']}/connection", headers=ADMIN).json()["webhook_url"].rsplit("/", 1)[-1]
    webhook = f"/webhooks/vobiz/{line['id']}/{secret}"
    doctor = client.post(prefix + "/doctors", headers=ADMIN, json={"name": "Dr. Asha Menon", "department": "Paediatrics"}).json()["id"]
    slot = client.post(prefix + "/appointment-slots", headers=ADMIN, json={
        "doctor_id": doctor, "start_at": f"{DAY}T16:00:00+05:30", "end_at": f"{DAY}T16:30:00+05:30"}).json()["id"]
    services = client.app.state.services
    prompts = []
    context = {"slot": slot, "appointment": None}

    async def stream(messages, tools):
        prompts.append(json.dumps(messages))
        if messages[-1]["role"] == "tool":
            yield {"content": "Okay."}
            return
        user = next(m["content"] for m in reversed(messages) if m["role"] == "user")
        if "availab" in user:
            name, args = "check_appointment_slots", {"date": DAY}
        elif "Book" in user:
            # the model volunteers a different number; the server must ignore it
            name, args = "book_appointment", {
                "slot_id": context["slot"], "patient_name": "Arun K", "patient_ref": "+919111111111"}
        elif "my appointment" in user:
            name, args = "find_appointment", {"patient_ref": "+919111111111"}
        elif "cancel" in user:
            name, args = "cancel_appointment", {"appointment_id": context["appointment"]}
        else:
            yield {"content": "Okay."}
            return
        yield {"tool_calls": [{"index": 0, "id": name, "function": {"name": name, "arguments": json.dumps(args)}}]}

    async def fast_answer(*args):
        return None, "miss", 0

    async def retrieve(*args):
        return []

    services.llm = SimpleNamespace(stream=stream)
    services.knowledge = SimpleNamespace(fast_answer=fast_answer, retrieve=retrieve, embedder=None, corpora={})
    transcripts = []
    script = {"turns": []}

    async def scripted_run(self):
        spoken = []

        async def say(text, **kwargs):
            spoken.append(text)
            if kwargs.get("action_id"):
                await self.services.actions.arm(kwargs["action_id"], self.id)

        async def say_stream(segments, **kwargs):
            async for text in segments:
                spoken.append(text)

        self.say, self.say_stream = say, say_stream
        for text in script["turns"]:
            await self.respond(text, time.perf_counter())
        transcripts.append(spoken)

    monkeypatch.setattr(CallSession, "run", scripted_run)

    def call(turns, call_id):
        script["turns"] = turns
        assert client.post(webhook, data={"CallUUID": call_id, "From": NUMBER}).status_code == 200
        with client.websocket_connect(f"/ws/vobiz/{line['id']}/{secret}") as ws:
            start(ws, call_id)
            assert ws.receive()["type"] == "websocket.close"
        return transcripts[-1]

    # Call 1: ask availability, book, nothing exists until the caller confirms, then confirm.
    first = call(["Is there availability on Friday?", "Book the 4 PM slot for Arun",
                  "yes confirm"], "carrier-call-1")
    booked = [t for t in first if "Should I book" in t]
    assert booked and "Dr. Asha Menon" in booked[0] and "4:00 PM" in booked[0]
    assert first[-1] == "Done. Your appointment is booked."
    appointments = client.get(prefix + "/appointments", headers=ADMIN).json()
    assert len(appointments) == 1 and appointments[0]["status"] == "booked"
    assert appointments[0]["doctor"] == "Dr. Asha Menon"
    assert client.get(prefix + "/bookings", headers=ADMIN).json()[0]["lead_name"] == "Arun K with Dr. Asha Menon"
    db = sqlite3.connect(services.settings.database)
    stored_ref = db.execute("SELECT patient_ref FROM appointments").fetchone()[0]
    db.close()
    assert stored_ref.startswith("cid:") and "9111111111" not in stored_ref and "9000000002" not in stored_ref
    calls = client.get(prefix + "/calls?provider=vobiz", headers=ADMIN).json()
    assert calls[0]["metrics"]["caller_masked"] == "••••0002"
    # privacy: the number, the hash and the carrier call id never reach the language model or the API
    blob = json.dumps(calls) + json.dumps(appointments) + " ".join(prompts)
    assert NUMBER not in blob and "9000000002" not in blob and "cid:" not in blob and "carrier-call-1" not in blob

    # Call 2, same caller ID: the appointment is found without a spoken number, then cancelled.
    context["appointment"] = appointments[0]["id"]
    second = call(["Find my appointment please", "I want to cancel it", "yes confirm"], "carrier-call-2")
    assert any("Should I cancel" in t for t in second)
    assert second[-1] == "Done. Your appointment is cancelled."
    assert client.get(prefix + "/appointments", headers=ADMIN).json()[0]["status"] == "cancelled"
    assert client.get(prefix + "/doctors", headers=ADMIN).status_code == 200

    # Call 3: an urgent caller gets the fixed redirect and nothing is staged.
    third = call(["my father has chest pain"], "carrier-call-3")
    assert third == [URGENT_REPLY]
    # Capacity is released after every call and no call left an action armed.
    assert services.capacity.snapshot()["active_calls"] == 0
    assert client.get(prefix + "/calls?status=active", headers=ADMIN).json() == []


def test_spoken_reference_is_ignored_when_caller_id_is_known_and_required_when_not():
    import asyncio

    from omnivoice.actions import ActionEngine
    from omnivoice.appointments import AppointmentService, register_appointment_tools
    from omnivoice.store import Store
    from omnivoice.tools import ToolContext, ToolRegistry

    async def run(tmp):
        store = Store(tmp / "ref.db")
        await store.open()
        tenant = (await store.create_tenant({"name": "A", "language": "en-IN", "vertical": "clinic"}))["id"]
        service = AppointmentService(store)
        registry = ToolRegistry(store, ActionEngine(store, None))
        register_appointment_tools(registry, service)
        doctor = await service.add_doctor(tenant, "Dr. A", "General")
        slot = await service.add_slot(tenant, doctor, f"{DAY}T16:00:00+05:30", f"{DAY}T16:30:00+05:30")
        anonymous = ToolContext(tenant, "anon", {})
        await registry.invoke(anonymous, "check_appointment_slots", {"date": DAY})
        refused = await registry.invoke(anonymous, "book_appointment", {"slot_id": slot, "patient_name": "X"})
        assert refused.error_code == "identity_required"
        known = ToolContext(tenant, "known", {"caller_ref": "cid:verified"})
        await registry.invoke(known, "check_appointment_slots", {"date": DAY})
        staged = await registry.invoke(known, "book_appointment", {
            "slot_id": slot, "patient_name": "X", "patient_ref": "someone-else"})
        assert staged.success
        row = await store.one("SELECT arguments FROM actions WHERE id=?", (staged.data["action_id"],))
        assert json.loads(row["arguments"])["patient_ref"] == "cid:verified"
        assert (await registry.invoke(known, "find_appointment", {"patient_ref": "someone-else"})).data["found"] is False
        await store.close()

    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as directory:
        asyncio.run(run(Path(directory)))
