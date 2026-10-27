"""Marked demo slot speech uses actual tenant rows and the existing action gate."""

import asyncio
import time
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from omnivoice.actions import ActionEngine
from omnivoice.config import Settings
from omnivoice.demo_booking import availability_arguments, matching_offered_slots, spoken_slots
from omnivoice.demo_fixture import ZONE, _slot_times, prepare_demo
from omnivoice.sales import SalesService, register_sales_tools
from omnivoice.session import CallSession
from omnivoice.store import Store
from omnivoice.tools import ToolContext, ToolRegistry, ToolResult


def test_spoken_date_normalization_and_unambiguous_selection():
    today = date(2026, 10, 27)
    assert availability_arguments("Check available demo slots.", today=today) == {}
    assert availability_arguments("What slots are available tomorrow?", today=today) == {
        "date": "2026-10-28"
    }
    assert availability_arguments("What demo slots do you have on October 28?", today=today) == {
        "date": "2026-10-28"
    }
    assert availability_arguments("Do you have anything Wednesday afternoon?", today=today) == {
        "date": "2026-10-28", "time_preference": "afternoon"
    }
    rows = [{"id": "one", "start_at": "2026-10-28T16:00:00+05:30"},
            {"id": "two", "start_at": "2026-10-28T17:00:00+05:30"}]
    assert matching_offered_slots("Book the 4 PM slot.", rows) == [rows[0]]
    assert matching_offered_slots("Book the four PM slot.", rows) == [rows[0]]
    assert "October 28" in spoken_slots(rows)


def test_fixture_slots_match_final_demo_date():
    starts = [datetime.fromisoformat(start) for start, _ in _slot_times(
        datetime(2026, 10, 27, 12, tzinfo=ZONE)
    )]
    assert [(value.date().isoformat(), value.hour) for value in starts] == [
        ("2026-10-28", 16), ("2026-10-28", 17), ("2026-10-29", 11)
    ]


@pytest.fixture
async def marked_session(tmp_path):
    path = Path(tmp_path) / "sales.db"
    tenant_id = prepare_demo(path)["tenant_id"]
    store = Store(path)
    await store.open()
    actions = ActionEngine(store, None)
    registry = ToolRegistry(store, actions)
    register_sales_tools(registry, SalesService(store))

    async def no_fast_answer(*_args):
        return None, "miss", 0

    async def no_retrieval(*_args):
        return []

    async def no_stream(*_args):
        yield {"content": "Okay."}

    services = SimpleNamespace(
        settings=Settings(_env_file=None), actions=actions, tool_registry=registry,
        knowledge=SimpleNamespace(fast_answer=no_fast_answer, retrieve=no_retrieval),
        llm=SimpleNamespace(stream=no_stream), vad=SimpleNamespace(session=lambda: None),
    )
    session = CallSession("marked-demo", await store.tenant(tenant_id), None, services)
    spoken = []

    async def say(text, **kwargs):
        spoken.append(text)
        if kwargs.get("action_id"):
            await actions.arm(kwargs["action_id"], session.id)

    session.say = say
    session.say_stream = lambda *_args, **_kwargs: asyncio.sleep(0)
    yield session, store, registry, actions, spoken, tenant_id
    await store.close()


async def test_generic_date_specific_and_confirmation(marked_session):
    session, store, registry, actions, spoken, tenant_id = marked_session
    await session.respond("Check available demo slots.", time.perf_counter())
    assert "4 PM" in spoken[-1] and "5 PM" in spoken[-1]
    assert len(session.sales_state["offered_slots"]) == 3
    assert session.metrics["turns"][-1]["path"] == "demo_sales_tool"
    first = datetime.fromisoformat(session.sales_state["offered_slot_details"][0]["start_at"])
    await session.respond(
        f"What demo slots do you have on {first:%B} {first.day}, {first.year}?",
        time.perf_counter(),
    )
    assert "4 PM" in spoken[-1] and "5 PM" in spoken[-1]
    assert "11 AM" not in spoken[-1]
    assert len(session.sales_state["offered_slots"]) == 2
    await session.respond("Book the 4 PM slot.", time.perf_counter())
    assert "Should I book" in spoken[-1] and "4:00 PM" in spoken[-1]
    assert await store.rows("SELECT id FROM demo_bookings WHERE tenant_id=?", (tenant_id,)) == []
    staged = await store.one("SELECT status FROM actions WHERE call_id=?", (session.id,))
    assert staged["status"] == "armed"
    await session.respond("Yes.", time.perf_counter())
    assert spoken[-1] == "Done. Your demo is booked."
    assert len(await store.rows("SELECT id FROM demo_bookings WHERE tenant_id=?", (tenant_id,))) == 1
    await session.respond("Yes.", time.perf_counter())
    assert len(await store.rows("SELECT id FROM demo_bookings WHERE tenant_id=?", (tenant_id,))) == 1
    assert (await registry.invoke(ToolContext(tenant_id, "new-call", {}), "check_demo_slots", {
        "date": first.date().isoformat(),
    })).data["slots"][0]["start_at"].endswith("17:00:00+05:30")


async def test_no_slot_and_tool_failure_language(marked_session, monkeypatch):
    session, _, registry, _, spoken, _ = marked_session
    await session.respond("What demo slots do you have on October 28, 2039?", time.perf_counter())
    assert "couldn't find" in spoken[-1].casefold()
    assert "available" in spoken[-1].casefold()

    async def failed(*_args):
        return ToolResult(False, "check_demo_slots", error_code="timeout")

    monkeypatch.setattr(registry, "invoke", failed)
    await session.respond("Check available demo slots.", time.perf_counter())
    assert spoken[-1] == "I couldn't check demo availability right now."
    assert "no slots" not in spoken[-1].casefold()


async def test_negative_confirmation_never_books(marked_session):
    session, store, _, actions, spoken, tenant_id = marked_session
    await session.respond("Check available demo slots.", time.perf_counter())
    await session.respond("Book the 4 PM slot.", time.perf_counter())
    assert "Should I book" in spoken[-1]
    await session.respond("No.", time.perf_counter())
    assert await store.rows("SELECT id FROM demo_bookings WHERE tenant_id=?", (tenant_id,)) == []
