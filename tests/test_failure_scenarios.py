"""Phase 2 failure-scenario regression suite (OV-037).

Evidence class: deterministic/scripted. No carrier, speech provider or LLM is called; the LLM is
a scripted stub and external tool I/O is faked. Each scenario asserts the three things the product
contract requires: the action state transition, what the caller is told, and the persisted audit row.
"""
import asyncio
import json
import time
from types import SimpleNamespace

import httpx
import pytest

from omnivoice.actions import ActionEngine
from omnivoice.config import Settings
from omnivoice.sales import SalesService, register_sales_tools
from omnivoice.session import CallSession
from omnivoice.store import Store
from omnivoice.tools import ToolContext, ToolRegistry

SLOT_START = "2030-03-08T16:00:00+05:30"
SLOT_END = "2030-03-08T16:30:00+05:30"


@pytest.fixture
async def world(tmp_path):
    store = Store(tmp_path / "failure.db")
    await store.open()
    tenant = await store.create_tenant({"name": "Clinic", "language": "en-IN"})
    service = SalesService(store)
    actions = ActionEngine(store, None)
    registry = ToolRegistry(store, actions)
    register_sales_tools(registry, service)
    lead = await service.add_lead(tenant["id"], "Arun", "+910000000001")
    slot = await service.add_slot(tenant["id"], SLOT_START, SLOT_END)
    yield SimpleNamespace(
        store=store, service=service, actions=actions, registry=registry,
        tenant=tenant["id"], lead=lead, slot=slot,
    )
    await store.close()


async def make_session(world, call_id):
    """A CallSession whose LLM only proposes the booking when the caller asks to book."""
    tenant = await world.store.tenant(world.tenant)
    tenant["config"].update({"greeting": "Hi", "backchannels": [], "confirmation_phrases": ["yes"]})
    spoken = []

    async def stream(messages, tools):
        if "book" in messages[-1]["content"].casefold():
            yield {"tool_calls": [{"index": 0, "id": "booking", "function": {
                "name": "schedule_demo",
                "arguments": json.dumps({"lead_id": world.lead, "slot_id": world.slot}),
            }}]}
        else:
            yield {"content": "Okay."}

    async def fast_answer(*_args):
        return None, "miss", 0

    async def retrieve(*_args):
        return []

    services = SimpleNamespace(
        settings=Settings(_env_file=None), actions=world.actions, tool_registry=world.registry,
        llm=SimpleNamespace(stream=stream),
        knowledge=SimpleNamespace(fast_answer=fast_answer, retrieve=retrieve),
        vad=SimpleNamespace(session=lambda: None),
    )
    session = CallSession(call_id, tenant, None, services)
    ctx = ToolContext(world.tenant, call_id, {})
    assert (await world.registry.invoke(ctx, "lookup_lead", {"identifier": "+910000000001"})).success
    assert (await world.registry.invoke(ctx, "check_demo_slots", {"date": "2030-03-08"})).success
    session.sales_state.update(ctx.state)

    async def say(text, **kwargs):
        spoken.append(text)
        if kwargs.get("action_id"):
            await world.actions.arm(kwargs["action_id"], call_id)

    async def say_stream(*_args, **_kwargs):
        return None

    session.say = say
    session.say_stream = say_stream
    return session, spoken


async def action_rows(world, call_id):
    return await world.store.rows(
        "SELECT status, result FROM actions WHERE call_id=? ORDER BY created", (call_id,),
    )


async def bookings(world):
    return await world.store.rows("SELECT id FROM demo_bookings")


async def add_external_write(world, name="legacy_write"):
    tool = {
        "name": name, "description": "External write", "kind": "write",
        "parameters": {"type": "object", "properties": {"value": {"type": "string"}},
                       "required": ["value"], "additionalProperties": False},
        "confirmation_template": "Set {value}?", "url": "https://example.com/write",
    }
    await world.store.execute("INSERT INTO tools VALUES (?,?,?)", (world.tenant, name, json.dumps(tool)))


# 1. No or stale slot ---------------------------------------------------------------------------

async def test_no_slot_on_requested_date_stages_nothing(world):
    ctx = ToolContext(world.tenant, "no-slot", {})
    empty = await world.registry.invoke(ctx, "check_demo_slots", {"date": "2031-01-01"})
    assert empty.success and empty.data["slots"] == []
    attempt = await world.registry.invoke(ctx, "schedule_demo", {
        "lead_id": world.lead, "slot_id": world.slot,
    })
    assert not attempt.success and attempt.error_code == "selection_required"
    assert await action_rows(world, "no-slot") == []
    assert await bookings(world) == []


async def test_stale_slot_is_reported_failed_not_booked_twice(world):
    first, first_spoken = await make_session(world, "caller-one")
    second, second_spoken = await make_session(world, "caller-two")
    for session in (first, second):
        await session.respond("Please book the 4 PM slot", time.perf_counter())
    assert all("Should I book" in spoken[-1] for spoken in (first_spoken, second_spoken))
    await first.respond("yes", time.perf_counter())
    await second.respond("yes", time.perf_counter())
    assert first_spoken[-1] == "Done. Your demo is booked."
    assert second_spoken[-1] == "Sorry, that slot is no longer available. Please choose another time."
    assert len(await bookings(world)) == 1
    [loser] = await action_rows(world, "caller-two")
    assert loser["status"] == "failed"
    assert json.loads(loser["result"])["error_code"] == "slot_unavailable"
    [winner] = await action_rows(world, "caller-one")
    assert winner["status"] == "committed"


# 2. Ambiguous confirmation ---------------------------------------------------------------------

@pytest.mark.parametrize("reply", ["maybe", "yes but at five instead", "hmm let me think"])
async def test_ambiguous_confirmation_never_books_and_cancels_the_proposal(world, reply):
    session, spoken = await make_session(world, "ambiguous")
    await session.respond("Please book the 4 PM slot", time.perf_counter())
    assert [row["status"] for row in await action_rows(world, "ambiguous")] == ["armed"]
    await session.respond(reply, time.perf_counter())
    # The reply is handled as ordinary dialogue (streamed, not recorded by this stub): the caller is
    # never told a booking happened, and the pending proposal is withdrawn.
    assert not any("Done" in text or "booked." in text for text in spoken)
    assert [row["status"] for row in await action_rows(world, "ambiguous")] == ["cancelled"]
    await session.respond("yes", time.perf_counter())
    assert await bookings(world) == []
    assert [row["status"] for row in await action_rows(world, "ambiguous")] == ["cancelled"]


# 3. Duplicate confirmation ---------------------------------------------------------------------

async def test_concurrent_duplicate_confirmation_commits_once(world):
    session, _ = await make_session(world, "dup")
    await session.respond("Please book the 4 PM slot", time.perf_counter())
    results = await asyncio.gather(*(
        world.actions.confirm(world.tenant, "dup", "yes", True, ["yes"]) for _ in range(3)
    ))
    assert [item["status"] for item in results if item] == ["committed"]
    assert results.count(None) == 2
    assert len(await bookings(world)) == 1
    assert [row["status"] for row in await action_rows(world, "dup")] == ["committed"]


async def test_repeated_yes_after_commit_does_not_rebook(world):
    session, spoken = await make_session(world, "repeat")
    await session.respond("Please book the 4 PM slot", time.perf_counter())
    await session.respond("yes", time.perf_counter())
    assert spoken[-1] == "Done. Your demo is booked."
    await session.respond("yes", time.perf_counter())
    assert len(await bookings(world)) == 1
    assert [row["status"] for row in await action_rows(world, "repeat")] == ["committed"]


# 4. Provider timeout ---------------------------------------------------------------------------

async def test_provider_timeout_is_unknown_and_never_retried(world):
    await add_external_write(world)
    calls = []

    async def timing_out(tool, arguments, action_id=None):
        calls.append(action_id)
        raise httpx.ReadTimeout("provider did not answer")

    world.actions.invoke = timing_out
    staged = await world.registry.invoke(ToolContext(world.tenant, "timeout"), "legacy_write", {"value": "A"})
    await world.actions.arm(staged.data["action_id"], "timeout")
    tenant = await world.store.tenant(world.tenant)
    tenant["config"].update({"greeting": "Hi", "backchannels": [], "confirmation_phrases": ["yes"]})
    session = CallSession("timeout", tenant, None, SimpleNamespace(
        settings=Settings(_env_file=None), actions=world.actions, vad=SimpleNamespace(session=lambda: None),
    ))
    spoken = []

    async def say(text, **_kwargs):
        spoken.append(text)

    session.say = say
    await session.respond("yes", time.perf_counter())
    assert "could not verify" in spoken[-1]
    [row] = await action_rows(world, "timeout")
    assert row["status"] == "unknown"
    assert "manual reconciliation" in json.loads(row["result"])["message"]
    assert session.metrics["tool_summary"]["unknown_outcome"] == 1
    await session.respond("yes", time.perf_counter())
    assert len(calls) == 1  # an uncertain write must never be replayed
    assert calls == [staged.data["action_id"]]  # idempotency key carried for reconciliation


# 5. Caller interruption ------------------------------------------------------------------------

async def test_barge_in_cancels_the_pending_proposal(world):
    session, spoken = await make_session(world, "barge")

    async def clear():
        return None

    async def cancel():
        return None

    session.transport = SimpleNamespace(clear=clear)
    session.tts = SimpleNamespace(cancel=cancel)
    await session.respond("Please book the 4 PM slot", time.perf_counter())
    assert [row["status"] for row in await action_rows(world, "barge")] == ["armed"]
    await session.interrupt()
    assert [row["status"] for row in await action_rows(world, "barge")] == ["cancelled"]
    await session.respond("yes", time.perf_counter())
    assert await bookings(world) == []
    assert len(session.metrics["barge_in"]) == 1


# 6. Disconnected call --------------------------------------------------------------------------

async def test_disconnect_cancels_pending_proposal(world):
    session, _ = await make_session(world, "gone")
    await session.respond("Please book the 4 PM slot", time.perf_counter())
    await world.actions.cancel("gone")  # exactly what CallSession.run() does in its finally block
    assert [row["status"] for row in await action_rows(world, "gone")] == ["cancelled"]
    assert await world.actions.confirm(world.tenant, "gone", "yes", True, ["yes"]) is None
    assert await bookings(world) == []


async def test_disconnect_mid_commit_still_persists_the_outcome(world):
    session, _ = await make_session(world, "midflight")
    await session.respond("Please book the 4 PM slot", time.perf_counter())
    started, release = asyncio.Event(), asyncio.Event()
    handler = world.actions.local_writes["schedule_demo"]

    async def slow(*args):
        started.set()
        await release.wait()
        return await handler(*args)

    world.actions.local_writes["schedule_demo"] = slow
    waiting = asyncio.create_task(world.actions.confirm(world.tenant, "midflight", "yes", True, ["yes"]))
    await started.wait()
    waiting.cancel()  # the caller hangs up while the write is executing
    with pytest.raises(asyncio.CancelledError):
        await waiting
    assert [row["status"] for row in await action_rows(world, "midflight")] == ["executing"]
    release.set()
    await asyncio.gather(*world.actions.tasks)
    [row] = await action_rows(world, "midflight")
    assert row["status"] == "committed" and json.loads(row["result"])["ok"] is True
    assert len(await bookings(world)) == 1
