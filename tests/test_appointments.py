"""Clinic appointment tools (OV-078): selection validation, once-only commits, tenancy, verticals."""
import asyncio
import sqlite3
from types import SimpleNamespace

import pytest

from omnivoice.actions import ActionEngine
from omnivoice.appointments import AppointmentService, register_appointment_tools
from omnivoice.emergency import URGENT_REPLY, is_urgent
from omnivoice.sales import SalesService, register_sales_tools
from omnivoice.store import Store
from omnivoice.tools import ToolContext, ToolRegistry

DAY = "2030-03-08"


def at(hour, minute=0, day=DAY):
    return f"{day}T{hour:02}:{minute:02}:00+05:30", f"{day}T{hour:02}:{minute + 30:02}:00+05:30"


@pytest.fixture
async def clinic(tmp_path):
    store = Store(tmp_path / "clinic.db")
    await store.open()
    a = await store.create_tenant({"name": "A", "language": "en-IN", "vertical": "clinic"})
    b = await store.create_tenant({"name": "B", "language": "en-IN", "vertical": "clinic"})
    s = await store.create_tenant({"name": "S", "language": "en-IN"})
    service = AppointmentService(store)
    actions = ActionEngine(store, None)
    registry = ToolRegistry(store, actions)
    register_sales_tools(registry, SalesService(store))
    register_appointment_tools(registry, service)
    doctor_a = await service.add_doctor(a["id"], "Dr. Asha Menon", "Paediatrics")
    doctor_b = await service.add_doctor(b["id"], "Dr. Ravi Nair", "Dermatology")
    slot_a1 = await service.add_slot(a["id"], doctor_a, *at(16))
    slot_a2 = await service.add_slot(a["id"], doctor_a, *at(17))
    slot_b = await service.add_slot(b["id"], doctor_b, *at(16))
    yield SimpleNamespace(
        store=store, service=service, actions=actions, registry=registry,
        a=a["id"], b=b["id"], s=s["id"], doctor_a=doctor_a, doctor_b=doctor_b,
        slot_a1=slot_a1, slot_a2=slot_a2, slot_b=slot_b,
    )
    await store.close()


async def offered(clinic, tenant=None, call="call", **filters):
    ctx = ToolContext(tenant or clinic.a, call, {})
    result = await clinic.registry.invoke(ctx, "check_appointment_slots", {"date": DAY, **filters})
    assert result.success
    return ctx


async def commit(clinic, staged, call, tenant=None, phrase="yes"):
    assert staged.success and staged.confirmation_required
    assert await clinic.actions.arm(staged.data["action_id"], call) == 1
    return await clinic.actions.confirm(tenant or clinic.a, call, phrase, True, [phrase])


async def count(clinic, sql, *args):
    return (await clinic.store.rows(sql, args))[0]["n"]


async def test_tools_are_visible_only_to_their_vertical(clinic):
    clinic_names = {t["name"] for t in await clinic.registry.llm_tools(clinic.a)}
    sales_names = {t["name"] for t in await clinic.registry.llm_tools(clinic.s)}
    appointment_tools = {
        "list_doctors", "check_appointment_slots", "find_appointment",
        "book_appointment", "cancel_appointment", "reschedule_appointment", "request_callback",
    }
    sales_tools = {"lookup_lead", "check_demo_slots", "schedule_demo", "create_followup"}
    assert appointment_tools <= clinic_names and not sales_tools & clinic_names
    assert sales_tools <= sales_names and not appointment_tools & sales_names
    assert "get_business_profile" not in clinic_names or "get_business_profile" in sales_names


async def test_sales_tenant_cannot_invoke_appointment_tools(clinic):
    ctx = ToolContext(clinic.s, "x", {})
    result = await clinic.registry.invoke(ctx, "check_appointment_slots", {})
    assert result.error_code == "unauthorized_tool"


async def test_slots_are_tenant_scoped_and_set_selection_state(clinic):
    ctx = await offered(clinic)
    assert set(ctx.state["offered_appt_slots"]) == {clinic.slot_a1, clinic.slot_a2}
    assert clinic.slot_b not in ctx.state["offered_appt_slots"]
    detail = ctx.state["offered_appt_slot_details"][0]
    assert detail["doctor"] == "Dr. Asha Menon" and detail["department"] == "Paediatrics"
    other = await offered(clinic, clinic.b, "other")
    assert other.state["offered_appt_slots"] == [clinic.slot_b]
    afternoon = await offered(clinic, call="f", time_preference="evening")
    assert afternoon.state["offered_appt_slots"] == [clinic.slot_a2]


async def test_booking_requires_an_offered_slot(clinic):
    ctx = ToolContext(clinic.a, "unoffered", {})
    staged = await clinic.registry.invoke(ctx, "book_appointment", {
        "slot_id": clinic.slot_a1, "patient_name": "Arun K", "patient_ref": "+910000000001",
    })
    assert staged.error_code == "selection_required"
    assert await clinic.store.rows("SELECT id FROM actions WHERE call_id=?", ("unoffered",)) == []
    ctx = await offered(clinic, call="foreign")
    cross = await clinic.registry.invoke(ctx, "book_appointment", {
        "slot_id": clinic.slot_b, "patient_name": "Arun K", "patient_ref": "+910000000001",
    })
    assert cross.error_code == "selection_required"


async def test_booking_summary_reads_back_patient_doctor_date_and_time(clinic):
    ctx = await offered(clinic, call="summary")
    staged = await clinic.registry.invoke(ctx, "book_appointment", {
        "slot_id": clinic.slot_a1, "patient_name": "Arun K", "patient_ref": "+910000000001",
    })
    assert staged.safe_summary == (
        "Should I book Arun K with Dr. Asha Menon (Paediatrics) on Friday, 08 March 2030 at 4:00 PM?"
    )


async def test_booking_commits_once_and_blocks_a_repeated_yes(clinic):
    ctx = await offered(clinic, call="book")
    staged = await clinic.registry.invoke(ctx, "book_appointment", {
        "slot_id": clinic.slot_a1, "patient_name": "Arun K", "patient_ref": "+910000000001",
    })
    assert await clinic.actions.confirm(clinic.a, "book", "yes", True, ["yes"]) is None  # not armed yet
    committed = await commit(clinic, staged, "book")
    assert committed["status"] == "committed"
    assert await clinic.actions.confirm(clinic.a, "book", "yes", True, ["yes"]) is None  # no second commit
    assert await count(clinic, "SELECT count(*) AS n FROM appointments WHERE status='booked'") == 1
    assert (await clinic.store.one(
        "SELECT status FROM appointment_slots WHERE id=?", (clinic.slot_a1,)
    ))["status"] == "booked"


async def test_non_confirmation_leaves_no_appointment(clinic):
    ctx = await offered(clinic, call="refuse")
    staged = await clinic.registry.invoke(ctx, "book_appointment", {
        "slot_id": clinic.slot_a1, "patient_name": "Arun K", "patient_ref": "+910000000001",
    })
    await clinic.actions.arm(staged.data["action_id"], "refuse")
    assert await clinic.actions.confirm(clinic.a, "refuse", "no thanks", True, ["yes"]) is None
    assert await count(clinic, "SELECT count(*) AS n FROM appointments") == 0


async def test_two_calls_cannot_double_book_one_slot(clinic):
    results = []
    for call in ("one", "two"):
        ctx = await offered(clinic, call=call)
        staged = await clinic.registry.invoke(ctx, "book_appointment", {
            "slot_id": clinic.slot_a1, "patient_name": "Arun K" if call == "one" else "Bina P",
            "patient_ref": "+910000000001" if call == "one" else "+910000000002",
        })
        await clinic.actions.arm(staged.data["action_id"], call)
        results.append(staged)
    outcomes = await asyncio.gather(
        clinic.actions.confirm(clinic.a, "one", "yes", True, ["yes"]),
        clinic.actions.confirm(clinic.a, "two", "yes", True, ["yes"]),
    )
    assert sorted(item["status"] for item in outcomes) == ["committed", "failed"]
    assert await count(clinic, "SELECT count(*) AS n FROM appointments WHERE status='booked'") == 1


async def test_database_allows_one_active_appointment_per_slot(clinic):
    ctx = await offered(clinic, call="dup")
    staged = await clinic.registry.invoke(ctx, "book_appointment", {
        "slot_id": clinic.slot_a1, "patient_name": "Arun K", "patient_ref": "+910000000001",
    })
    await commit(clinic, staged, "dup")
    with pytest.raises(sqlite3.IntegrityError):
        await clinic.store.execute(
            "INSERT INTO appointments VALUES (?,?,?,?,?,?,?,?,?)",
            ("f" * 32, clinic.a, clinic.slot_a1, "X", "ref-123", "c", "booked", 1.0, 1.0),
        )


async def book(clinic, call, name="Arun K", ref="+910000000001", slot=None):
    ctx = await offered(clinic, call=call)
    staged = await clinic.registry.invoke(ctx, "book_appointment", {
        "slot_id": slot or clinic.slot_a1, "patient_name": name, "patient_ref": ref,
    })
    assert (await commit(clinic, staged, call))["status"] == "committed"


async def test_find_and_cancel_frees_the_slot(clinic):
    await book(clinic, "seed")
    ctx = ToolContext(clinic.a, "cancel", {})
    assert (await clinic.registry.invoke(ctx, "find_appointment", {})).data["reason"] == "identity_required"
    found = await clinic.registry.invoke(ctx, "find_appointment", {"patient_ref": "+910000000001"})
    assert found.data["found"] and found.data["appointments"][0]["doctor"] == "Dr. Asha Menon"
    appointment_id = found.data["appointments"][0]["id"]
    staged = await clinic.registry.invoke(ctx, "cancel_appointment", {"appointment_id": appointment_id})
    assert staged.safe_summary == (
        "Should I cancel the appointment with Dr. Asha Menon on Friday, 08 March 2030 at 4:00 PM?"
    )
    assert (await commit(clinic, staged, "cancel"))["status"] == "committed"
    assert (await clinic.store.one(
        "SELECT status FROM appointment_slots WHERE id=?", (clinic.slot_a1,)
    ))["status"] == "available"
    rebook = await offered(clinic, call="rebook")
    assert clinic.slot_a1 in rebook.state["offered_appt_slots"]


async def test_cancel_requires_a_found_appointment_of_this_tenant(clinic):
    await book(clinic, "seed")
    mine = (await clinic.store.rows("SELECT id FROM appointments"))[0]["id"]
    ctx = ToolContext(clinic.a, "guess", {})
    assert (await clinic.registry.invoke(ctx, "cancel_appointment", {"appointment_id": mine})).error_code \
        == "selection_required"
    other = ToolContext(clinic.b, "other", {})
    lookup = await clinic.registry.invoke(other, "find_appointment", {"patient_ref": "+910000000001"})
    assert lookup.data == {"found": False, "reason": "not_found"}
    assert (await clinic.registry.invoke(other, "cancel_appointment", {"appointment_id": mine})).error_code \
        == "selection_required"


async def test_a_patient_only_sees_their_own_reference(clinic):
    await book(clinic, "seed")
    ctx = ToolContext(clinic.a, "wrong", {})
    result = await clinic.registry.invoke(ctx, "find_appointment", {"patient_ref": "+910000000099"})
    assert result.data == {"found": False, "reason": "not_found"}
    assert "my_appointments" not in ctx.state or ctx.state["my_appointments"] == []


async def test_reschedule_moves_atomically_and_reads_back_both_times(clinic):
    await book(clinic, "seed")
    ctx = await offered(clinic, call="move")
    found = await clinic.registry.invoke(ctx, "find_appointment", {"patient_ref": "+910000000001"})
    appointment_id = found.data["appointments"][0]["id"]
    staged = await clinic.registry.invoke(ctx, "reschedule_appointment", {
        "appointment_id": appointment_id, "new_slot_id": clinic.slot_a2,
    })
    assert "4:00 PM" in staged.safe_summary and "5:00 PM" in staged.safe_summary
    assert (await commit(clinic, staged, "move"))["status"] == "committed"
    status = {r["id"]: r["status"] for r in await clinic.store.rows("SELECT id,status FROM appointment_slots")}
    assert status[clinic.slot_a1] == "available" and status[clinic.slot_a2] == "booked"
    assert (await clinic.store.rows("SELECT slot_id FROM appointments"))[0]["slot_id"] == clinic.slot_a2


async def test_reschedule_to_a_taken_slot_fails_and_changes_nothing(clinic):
    await book(clinic, "first")
    await book(clinic, "second", name="Bina P", ref="+910000000002", slot=clinic.slot_a2)
    ctx = await offered(clinic, call="clash")
    found = await clinic.registry.invoke(ctx, "find_appointment", {"patient_ref": "+910000000001"})
    ctx.state["offered_appt_slots"] = [clinic.slot_a2]  # as if offered before it was taken
    staged = await clinic.registry.invoke(ctx, "reschedule_appointment", {
        "appointment_id": found.data["appointments"][0]["id"], "new_slot_id": clinic.slot_a2,
    })
    assert staged.error_code == "slot_unavailable"
    assert await count(clinic, "SELECT count(*) AS n FROM appointment_slots WHERE status='booked'") == 2


async def test_callback_request_is_confirmation_gated(clinic):
    ctx = ToolContext(clinic.a, "cb", {})
    staged = await clinic.registry.invoke(ctx, "request_callback", {
        "patient_name": "Arun K", "patient_ref": "+910000000001", "note": "Question about fees",
    })
    assert await count(clinic, "SELECT count(*) AS n FROM callback_requests") == 0
    assert (await commit(clinic, staged, "cb"))["status"] == "committed"
    assert await count(clinic, "SELECT count(*) AS n FROM callback_requests WHERE tenant_id=?", clinic.a) == 1


async def test_input_bounds_are_enforced(clinic):
    ctx = await offered(clinic, call="bounds")
    too_long = await clinic.registry.invoke(ctx, "book_appointment", {
        "slot_id": clinic.slot_a1, "patient_name": "x" * 101, "patient_ref": "+910000000001",
    })
    assert too_long.error_code == "invalid_arguments"
    extra = await clinic.registry.invoke(ctx, "book_appointment", {
        "slot_id": clinic.slot_a1, "patient_name": "Arun", "patient_ref": "+910000000001", "admin": True,
    })
    assert extra.error_code == "invalid_arguments"


async def test_doctor_slot_unique_per_time_and_tenant_scoped(clinic):
    with pytest.raises(sqlite3.IntegrityError):
        await clinic.service.add_slot(clinic.a, clinic.doctor_a, *at(16))
    with pytest.raises(ValueError):
        await clinic.service.add_slot(clinic.a, clinic.doctor_b, *at(9))  # other tenant's doctor


@pytest.mark.parametrize("text", [
    "I have chest pain and need a doctor", "he is unconscious", "I can't breathe properly",
    "she is bleeding heavily", "this is an emergency", "I think it is a heart attack",
    "I want to kill myself", "my child had a seizure",
])
def test_urgent_phrases_trigger_the_redirect(text):
    assert is_urgent(text)


@pytest.mark.parametrize("text", [
    "I would like to book an appointment for tomorrow", "what time do you open on Saturday",
    "yes please confirm", "cancel my appointment with the paediatrician", "",
])
def test_routine_phrases_do_not_trigger_the_redirect(text):
    assert not is_urgent(text)


def test_urgent_reply_names_emergency_services_and_gives_no_advice():
    assert "112" in URGENT_REPLY and "cannot give medical advice" in URGENT_REPLY


async def test_clinic_voice_flow_books_only_after_spoken_confirmation_and_redirects_urgent(clinic):
    import json
    import time

    from omnivoice.config import Settings
    from omnivoice.session import CallSession

    tenant = await clinic.store.tenant(clinic.a)
    tenant["config"].update({"greeting": "Hi", "backchannels": [], "confirmation_phrases": ["yes"]})
    spoken = []

    async def stream(messages, tools):
        if messages[-1]["role"] == "tool":
            payload = json.loads(messages[-1]["content"])
            assert payload["success"]
            yield {"content": "I have 4 PM and 5 PM with Dr. Asha Menon."}
            return
        user = next(m["content"] for m in reversed(messages) if m["role"] == "user")
        if "availab" in user:
            name, args = "check_appointment_slots", {"date": DAY}
        elif "Book" in user:
            name, args = "book_appointment", {
                "slot_id": clinic.slot_a1, "patient_name": "Arun K", "patient_ref": "+910000000001",
            }
        else:
            yield {"content": "Okay."}
            return
        yield {"tool_calls": [{"index": 0, "id": name, "function": {
            "name": name, "arguments": json.dumps(args),
        }}]}

    async def fast_answer(*args):
        return None, "miss", 0

    async def retrieve(*args):
        return []

    services = SimpleNamespace(
        settings=Settings(_env_file=None), actions=clinic.actions, tool_registry=clinic.registry,
        llm=SimpleNamespace(stream=stream),
        knowledge=SimpleNamespace(fast_answer=fast_answer, retrieve=retrieve),
        vad=SimpleNamespace(session=lambda: None),
    )
    session = CallSession("clinic-voice", tenant, None, services)

    async def say(text, **kwargs):
        spoken.append(text)
        if kwargs.get("action_id"):
            await clinic.actions.arm(kwargs["action_id"], "clinic-voice")

    async def say_stream(segments, **kwargs):
        async for text in segments:
            spoken.append(text)

    session.say, session.say_stream = say, say_stream
    await session.respond("Is there availability on Friday?", time.perf_counter())
    assert set(session.sales_state["offered_appt_slots"]) == {clinic.slot_a1, clinic.slot_a2}
    await session.respond("Book the 4 PM slot for Arun", time.perf_counter())
    assert "Dr. Asha Menon" in spoken[-1] and "4:00 PM" in spoken[-1] and "Should I book" in spoken[-1]
    assert await count(clinic, "SELECT count(*) AS n FROM appointments") == 0
    await session.respond("yes", time.perf_counter())
    assert spoken[-1] == "Done. Your appointment is booked."
    assert await count(clinic, "SELECT count(*) AS n FROM appointments WHERE status='booked'") == 1
    await session.respond("yes", time.perf_counter())
    assert await count(clinic, "SELECT count(*) AS n FROM appointments") == 1

    await session.respond("my father has chest pain", time.perf_counter())
    assert spoken[-1] == URGENT_REPLY


async def test_urgent_redirect_does_not_apply_to_sales_tenants(clinic):
    import time

    from omnivoice.config import Settings
    from omnivoice.session import CallSession

    tenant = await clinic.store.tenant(clinic.s)
    tenant["config"].update({"greeting": "Hi", "backchannels": [], "confirmation_phrases": ["yes"]})
    spoken = []

    async def stream(messages, tools):
        yield {"content": "Sure."}

    async def fast_answer(*args):
        return None, "miss", 0

    async def retrieve(*args):
        return []

    services = SimpleNamespace(
        settings=Settings(_env_file=None), actions=clinic.actions, tool_registry=clinic.registry,
        llm=SimpleNamespace(stream=stream),
        knowledge=SimpleNamespace(fast_answer=fast_answer, retrieve=retrieve),
        vad=SimpleNamespace(session=lambda: None),
    )
    session = CallSession("sales-urgent", tenant, None, services)

    async def say(text, **kwargs):
        spoken.append(text)

    async def say_stream(segments, **kwargs):
        async for text in segments:
            spoken.append(text)

    session.say, session.say_stream = say, say_stream
    await session.respond("this is an emergency", time.perf_counter())
    assert URGENT_REPLY not in spoken
