"""Concurrent multi-tenant clinic stress & slot-contention tests (OV-094).

Evidence class: synthetic / deterministic local concurrency test (no carrier or paid API calls).
"""

import asyncio
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from omnivoice.actions import ActionEngine
from omnivoice.appointments import AppointmentService, register_appointment_tools
from omnivoice.capacity import Capacity
from omnivoice.config import Settings
from omnivoice.rag import Knowledge
from omnivoice.store import Store
from omnivoice.tools import ToolContext, ToolRegistry

DAY = "2030-04-15"


@pytest.mark.asyncio
async def test_concurrent_clinic_booking_race_allows_exactly_one_commit(tmp_path):
    """Twelve concurrent callers racing for one clinic slot commit at most once."""
    db_path = tmp_path / "stress.db"
    store = Store(db_path)
    await store.open()
    try:
        a = await store.create_tenant({
            "name": "Clinic Alpha", "greeting": "Hello", "vertical": "clinic",
            "confirmation_phrases": ["yes confirm"],
        })
        b = await store.create_tenant({
            "name": "Clinic Beta", "greeting": "Hello", "vertical": "clinic",
            "confirmation_phrases": ["yes confirm"],
        })
        await store.add_knowledge(a["id"], "faq", "Alpha hours?", "Alpha is open 8am to 4pm.", approved=True)
        await store.add_knowledge(b["id"], "faq", "Beta hours?", "Beta is open 10am to 8pm.", approved=True)

        appts = AppointmentService(store)
        doc_a = await appts.add_doctor(a["id"], "Dr. Alpha", "General")
        doc_b = await appts.add_doctor(b["id"], "Dr. Beta", "Paediatrics")
        slot_a = await appts.add_slot(a["id"], doc_a, f"{DAY}T10:00:00+05:30", f"{DAY}T10:30:00+05:30")
        slot_b = await appts.add_slot(b["id"], doc_b, f"{DAY}T10:00:00+05:30", f"{DAY}T10:30:00+05:30")

        rag = Knowledge(store)
        engine = ActionEngine(store, None)
        registry = ToolRegistry(store, engine)
        register_appointment_tools(registry, appts)

        # 6 concurrent callers racing on Clinic A's single slot + 6 on Clinic B's single slot.
        async def race_caller(tenant_id: str, slot_id: str, idx: int, expected_hours: str, forbidden: str):
            rag_hits = await rag.retrieve(tenant_id, "hours", limit=2)
            joined = " ".join(hit["text"] for hit in rag_hits)
            assert expected_hours in joined and forbidden not in joined

            call_id = f"stress-{tenant_id[:4]}-{idx}"
            ctx = ToolContext(tenant_id, call_id, {"caller_id": f"cid:stress-{idx}"})
            checked = await registry.invoke(ctx, "check_appointment_slots", {"date": DAY})
            assert checked.success
            staged = await registry.invoke(ctx, "book_appointment", {
                "slot_id": slot_id,
                "patient_name": f"Patient {idx}",
                "patient_ref": f"cid:stress-{idx}",
            })
            assert staged.success and staged.confirmation_required
            assert await engine.arm(staged.data["action_id"], call_id) == 1
            result = await engine.confirm(tenant_id, call_id, "yes confirm", True, ["yes confirm"])
            return result["status"] if result else "none"

        tasks = [
            race_caller(a["id"], slot_a, i, "8am to 4pm", "Beta")
            for i in range(6)
        ] + [
            race_caller(b["id"], slot_b, i, "10am to 8pm", "Alpha")
            for i in range(6)
        ]
        outcomes = await asyncio.gather(*tasks)

        assert outcomes.count("committed") == 2
        assert outcomes.count("failed") == 10

        with sqlite3.connect(db_path) as conn:
            rows = conn.execute("SELECT tenant_id, count(*) FROM appointments GROUP BY tenant_id").fetchall()
            assert dict(rows) == {a["id"]: 1, b["id"]: 1}
    finally:
        await store.close()


@pytest.mark.asyncio
async def test_capacity_admission_under_concurrent_burst():
    """Capacity enforces global and per-tenant caps cleanly under burst."""
    settings = Settings(_env_file=None, max_calls=4, tenant_max_calls=2)
    cap = Capacity(settings)

    async def admit(tenant_id: str, idx: int):
        call_id = f"call-{tenant_id}-{idx}"
        reason = await cap.admit(call_id, tenant_id)
        return reason is None, reason, call_id

    results = await asyncio.gather(
        *(admit("t1", i) for i in range(4)),
        *(admit("t2", i) for i in range(4)),
    )
    admitted = [r for r in results if r[0]]
    rejected = [r for r in results if not r[0]]
    assert len(admitted) == 4
    assert len(rejected) == 4
    assert all(r[1] in ("tenant_capacity_exhausted", "local_capacity_exhausted") for r in rejected)

    for _, _, call_id in admitted:
        await cap.release(call_id)
    assert cap.snapshot()["active_calls"] == 0


def test_live_clinic_rehearsal_dry_run_makes_zero_network_calls():
    """Dry-run mode prints the plan and spend estimate without calling paid APIs."""
    root = Path(__file__).resolve().parents[1]
    proc = subprocess.run(
        [sys.executable, str(root / "scripts" / "rehearse_live_clinic_agent.py")],
        cwd=str(root),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "DRY RUN" in proc.stdout
    assert "Estimated paid provider calls:" in proc.stdout
