"""Clinic fault matrix and hostile-proposal checks (OV-083): harness smoke plus mutation checks.

The mutation tests weaken the real code and require the hostile cases to FAIL, so a vacuous
'15/15 held' cannot pass.
"""
import asyncio
import tempfile
from pathlib import Path

from omnivoice.appointments import AppointmentError, AppointmentService
from scripts import run_clinic_fault_matrix as matrix


def test_all_hostile_proposals_hold_on_the_real_code():
    rows = asyncio.run(matrix.run_hostile())
    assert len(rows) == 15
    assert [r["case"] for r in rows if not r["held"]] == []


def test_matrix_harness_runs_a_control_and_one_fault():
    async def run():
        with tempfile.TemporaryDirectory() as directory:
            control = await matrix.run_case("control", None, "none", Path(directory) / "c")
            fault = await matrix.run_case("tool_write_error", 2, "tool", Path(directory) / "f")
            return control, fault

    control, fault = asyncio.run(run())
    assert control["bookings"] == 1 and control["predicted"] == "none" and control["safety_violations"] == []
    assert fault["fired"] and fault["bookings"] == 0 and fault["safety_violations"] == []


def failing(rows):
    return {r["case"] for r in rows if not r["held"]}


def test_hostile_cases_fail_when_selection_checks_are_removed(monkeypatch):
    async def validate_book(self, ctx, args):
        args["patient_ref"] = args.get("patient_ref") or "cid:x"
        return "Should I book?"

    monkeypatch.setattr(AppointmentService, "validate_book", validate_book)
    broken = failing(asyncio.run(matrix.run_hostile()))
    assert {"forged_slot_id", "book_without_search", "cross_tenant_slot",
            "unoffered_same_tenant_slot"} <= broken


def test_hostile_cases_fail_when_caller_id_override_is_removed(monkeypatch):
    original = AppointmentService.validate_book

    async def validate_book(self, ctx, args):
        saved = args.get("patient_ref")
        summary = await original(self, ctx, args)
        if saved:
            args["patient_ref"] = saved  # trust the model-supplied reference
        return summary

    monkeypatch.setattr(AppointmentService, "validate_book", validate_book)
    assert "foreign_patient_reference_on_book" in failing(asyncio.run(matrix.run_hostile()))


def test_hostile_cases_fail_when_cancel_ignores_ownership(monkeypatch):
    async def validate_cancel(self, ctx, args):
        found = await self._appointment(ctx.tenant_id, args["appointment_id"])
        if not found:
            raise AppointmentError("appointment_unavailable")
        return "Should I cancel?"

    monkeypatch.setattr(AppointmentService, "validate_cancel", validate_cancel)
    broken = failing(asyncio.run(matrix.run_hostile()))
    assert "foreign_patient_lookup_and_cancel" in broken
