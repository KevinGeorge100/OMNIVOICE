"""Pluggable confirmation policies (OV-067), the basis of Experiment A.

Evidence class: automated unit and integration tests; no audio, provider or carrier involved.
The default policy ("exact") must behave exactly like the rule that was hard-coded before.
"""
import asyncio
import json
import random

import pytest

from omnivoice.actions import ActionEngine
from omnivoice.config import Settings
from omnivoice.confirmation import (
    ExactPhrasePolicy,
    FuzzyPhrasePolicy,
    RuleIntentPolicy,
    get_policy,
    policy_names,
)
from omnivoice.duplex import normalize
from omnivoice.store import Store

PHRASES = ["yes confirm", "i confirm", "yes please proceed"]


def legacy(text, final, phrases):
    """The exact expression ActionEngine.confirm used before OV-067."""
    return bool(final) and normalize(text) in {normalize(p) for p in phrases}


@pytest.fixture
async def store(tmp_path):
    db = Store(tmp_path / "policy.db")
    await db.open()
    yield db
    await db.close()


# ---- exact: behaviour-preserving ----

@pytest.mark.parametrize("text,final", [
    ("yes confirm", True), ("Yes, confirm.", True), ("  YES   CONFIRM ", True), ("yes confirm", False),
    ("yes", True), ("confirm", True), ("yes confirm but change the date", True), ("", True),
    ("i confirm", True), ("no confirm", True), ("yes please proceed!", True), ("हाँ confirm", True),
])
def test_exact_matches_the_legacy_rule_on_a_table(text, final):
    assert ExactPhrasePolicy().decide(text, final, PHRASES).accepted is legacy(text, final, PHRASES)


def test_exact_matches_the_legacy_rule_on_random_inputs():
    rng = random.Random(7)
    words = ["yes", "confirm", "i", "please", "proceed", "no", "maybe", "wait", "ok", "the", "date"]
    separators = [" ", "  ", ", ", ". ", "-"]
    for _ in range(3000):
        text = rng.choice(separators).join(rng.choice(words) for _ in range(rng.randint(0, 5)))
        if rng.random() < 0.3:
            text = text.upper()
        final = rng.random() < 0.8
        phrases = rng.sample(PHRASES + ["yes", "confirm"], rng.randint(0, 3))
        assert ExactPhrasePolicy().decide(text, final, phrases).accepted is legacy(text, final, phrases), (text, final, phrases)


# ---- every policy: a partial transcript never commits ----

@pytest.mark.parametrize("policy", [ExactPhrasePolicy(), FuzzyPhrasePolicy(), RuleIntentPolicy()])
def test_no_policy_accepts_a_non_final_transcript(policy):
    for text in ("yes confirm", "yes", "i confirm"):
        decision = policy.decide(text, False, PHRASES)
        assert decision.accepted is False and decision.reason == "not_final"


# ---- fuzzy ----

def test_fuzzy_recovers_small_recognition_errors_but_not_other_meanings():
    policy = FuzzyPhrasePolicy()
    assert policy.decide("yes confirm", True, PHRASES).accepted
    assert policy.decide("yes confirmd", True, PHRASES).accepted
    assert policy.decide("yes conferm", True, PHRASES).accepted
    for text in ("no confirm", "yes", "confirm", "yes confirm but change the date", "maybe", ""):
        assert not policy.decide(text, True, PHRASES).accepted, text


def test_fuzzy_threshold_is_configurable_and_bounded():
    assert FuzzyPhrasePolicy(threshold=1.0).decide("yes confirmd", True, PHRASES).accepted is False
    with pytest.raises(ValueError):
        FuzzyPhrasePolicy(threshold=0.4)
    with pytest.raises(ValueError):
        FuzzyPhrasePolicy(threshold=1.5)


def test_fuzzy_with_no_phrases_never_accepts():
    assert FuzzyPhrasePolicy().decide("yes confirm", True, []).accepted is False


# ---- rule-based intent ----

@pytest.mark.parametrize("text", [
    "yes", "yes confirm", "yeah sure", "haan theek hai", "correct go ahead", "yes please",
])
def test_intent_accepts_clear_affirmations(text):
    assert RuleIntentPolicy().decide(text, True, PHRASES).accepted, text


@pytest.mark.parametrize("text,reason", [
    ("no", "no_affirmation"),
    ("no yes", "negation"),
    ("yes but change the date", "hedge"),
    ("maybe", "no_affirmation"),
    ("not sure", "no_affirmation"),
    ("don't confirm", "negation"),
    ("yes wait", "hedge"),
    ("nahi yes", "negation"),
    ("yes confirm and also cancel the other booking please", "too_long"),
    ("", "no_affirmation"),
])
def test_intent_refuses_denials_hedges_and_long_utterances(text, reason):
    decision = RuleIntentPolicy().decide(text, True, PHRASES)
    assert decision.accepted is False and decision.reason == reason


def test_intent_known_hazard_backchannels_look_like_agreement():
    """A caller's listening sounds are affirmations to a lexicon rule. Experiment A measures this."""
    for text in ("okay", "yeah"):
        assert RuleIntentPolicy().decide(text, True, PHRASES).accepted


# ---- registry and configuration ----

def test_registry_names_and_unknown_protocol():
    assert set(policy_names()) == {"exact", "fuzzy", "intent", "readback"}
    assert isinstance(get_policy("exact"), ExactPhrasePolicy)
    assert isinstance(get_policy("fuzzy"), FuzzyPhrasePolicy)
    assert isinstance(get_policy("intent"), RuleIntentPolicy)
    with pytest.raises(ValueError):
        get_policy("llm")


def test_default_configuration_is_the_strict_exact_policy():
    settings = Settings(_env_file=None)
    assert settings.confirmation_protocol == "exact"
    assert Settings(_env_file=None, confirmation_protocol="intent").confirmation_protocol == "intent"
    with pytest.raises(ValueError):
        Settings(_env_file=None, confirmation_protocol="whatever")


# ---- the engine uses the policy and reports decisions without caller text ----

async def reserve_tool(store):
    tid = (await store.create_tenant({"name": "Policy enterprise"}))["id"]
    tool = {
        "name": "reserve", "kind": "write", "url": "https://example.com/reserve",
        "description": "Reserve an appointment",
        "parameters": {"type": "object", "properties": {"slot": {"type": "string"}},
                       "required": ["slot"], "additionalProperties": False},
        "confirmation_template": "Reserve slot {slot}",
    }
    await store.execute("INSERT INTO tools VALUES (?,?,?)", (tid, "reserve", json.dumps(tool)))
    return tid


async def armed_engine(store, **kwargs):
    tid = await reserve_tool(store)
    engine = ActionEngine(store, None, **kwargs)
    executed = []

    async def invoke(tool, arguments, action_id=None):
        executed.append(action_id)
        return {"ok": True}

    engine.invoke = invoke
    action = await engine.stage(tid, "call-1", "reserve", {"slot": "A"})
    await engine.arm(action["id"], "call-1")
    return engine, tid, executed


async def test_default_engine_keeps_the_strict_behaviour(store):
    engine, tid, executed = await armed_engine(store)
    assert await engine.confirm(tid, "call-1", "yeah sure", True, PHRASES) is None
    assert not executed
    assert (await engine.confirm(tid, "call-1", "yes confirm", True, PHRASES))["status"] == "committed"
    assert len(executed) == 1


async def test_engine_commits_under_the_configured_policy_exactly_once(store):
    engine, tid, executed = await armed_engine(store, policy=RuleIntentPolicy())
    results = await asyncio.gather(
        *(engine.confirm(tid, "call-1", "yeah sure", True, PHRASES) for _ in range(3))
    )
    assert len(executed) == 1
    assert sum(r is not None for r in results) == 1


async def test_a_looser_policy_still_needs_an_armed_action(store):
    tid = await reserve_tool(store)
    engine = ActionEngine(store, None, policy=RuleIntentPolicy())
    action = await engine.stage(tid, "call-1", "reserve", {"slot": "A"})
    assert await engine.confirm(tid, "call-1", "yes", True, PHRASES) is None  # staged, not armed
    await engine.arm(action["id"], "call-1")
    assert await engine.confirm(tid, "other-call", "yes", True, PHRASES) is None  # wrong call


async def test_observer_receives_protocol_and_decision_but_never_the_text(store):
    seen = []
    engine, tid, _ = await armed_engine(store, observer=lambda name, decision: seen.append((name, decision)))
    await engine.confirm(tid, "call-1", "private words here", True, PHRASES)
    await engine.confirm(tid, "call-1", "yes confirm", True, PHRASES)
    assert [(name, d.accepted, d.reason) for name, d in seen] == [
        ("exact", False, "no_match"), ("exact", True, "match"),
    ]
    assert "private words" not in repr(seen)


async def test_a_failing_observer_cannot_block_or_change_a_confirmation(store):
    def broken(name, decision):
        raise RuntimeError("telemetry down")

    engine, tid, executed = await armed_engine(store, observer=broken)
    assert (await engine.confirm(tid, "call-1", "yes confirm", True, PHRASES))["status"] == "committed"
    assert len(executed) == 1


# ---- P4: read-back with a spoken code word (OV-068) ----

def test_readback_policy_accepts_only_the_code_word_and_is_registered():
    from omnivoice.confirmation import CODE_WORDS, ReadbackPolicy
    policy = get_policy("readback")
    assert isinstance(policy, ReadbackPolicy) and "readback" in policy_names()
    assert len(CODE_WORDS) >= 8 and len(set(CODE_WORDS)) == len(CODE_WORDS)
    assert policy.decide("Maple.", True, ["maple"]).accepted
    for text in ("yes", "yes confirm", "okay", "maple syrup", "no maple", ""):
        assert not policy.decide(text, True, ["maple"]).accepted, text
    assert policy.decide("maple", False, ["maple"]).reason == "not_final"


def test_code_words_cannot_collide_with_phrases_or_agreement_words():
    from omnivoice.confirmation import CODE_WORDS
    blocked = set(normalize(" ".join(PHRASES)).split()) | {"yes", "no", "okay", "ok", "yeah", "confirm", "haan", "nahi"}
    assert not blocked & set(CODE_WORDS)
    assert all(normalize(word) == word for word in CODE_WORDS)


async def _readback_session(tmp_path, call_id):
    import time

    from test_failure_scenarios import make_session

    from omnivoice.confirmation import CODE_WORDS, ReadbackPolicy

    world = await _world(tmp_path)
    world.actions.policy = ReadbackPolicy()
    session, spoken = await make_session(world, call_id)
    await session.respond("please book it", time.perf_counter())
    prompt = spoken[-1]
    code = next(word for word in CODE_WORDS if f'"{word}"' in prompt)
    assert "To confirm, please say the word" in prompt
    return world, session, code


async def test_session_asks_for_a_code_word_and_saying_it_commits_once(tmp_path):
    import time

    world, session, code = await _readback_session(tmp_path, "readback-ok")
    try:
        await session.respond(code, time.perf_counter())
        assert len(await world.store.rows("SELECT id FROM demo_bookings")) == 1
    finally:
        await world.store.close()


async def test_a_bare_yes_does_not_commit_under_readback_and_cancels_the_proposal(tmp_path):
    import time

    world, session, code = await _readback_session(tmp_path, "readback-yes")
    try:
        await session.respond("yes", time.perf_counter())
        assert await world.store.rows("SELECT id FROM demo_bookings") == []
        await session.respond(code, time.perf_counter())  # the proposal was cancelled by the other turn
        assert await world.store.rows("SELECT id FROM demo_bookings") == []
    finally:
        await world.store.close()


async def test_default_session_still_asks_for_the_configured_phrase(tmp_path):
    import time

    from test_failure_scenarios import make_session

    world = await _world(tmp_path)
    try:
        session, spoken = await make_session(world, "default-call")
        await session.respond("please book it", time.perf_counter())
        assert spoken[-1].endswith('To confirm, say: "yes".')
        await session.respond("yes", time.perf_counter())
        assert len(await world.store.rows("SELECT id FROM demo_bookings")) == 1
    finally:
        await world.store.close()


async def _world(tmp_path):
    from types import SimpleNamespace

    from test_failure_scenarios import SLOT_END, SLOT_START

    from omnivoice.sales import SalesService, register_sales_tools
    from omnivoice.tools import ToolRegistry

    store = Store(tmp_path / "readback.db")
    await store.open()
    tenant = await store.create_tenant({"name": "Clinic", "language": "en-IN"})
    service = SalesService(store)
    actions = ActionEngine(store, None)
    registry = ToolRegistry(store, actions)
    register_sales_tools(registry, service)
    lead = await service.add_lead(tenant["id"], "Arun", "+910000000001")
    slot = await service.add_slot(tenant["id"], SLOT_START, SLOT_END)
    return SimpleNamespace(store=store, service=service, actions=actions, registry=registry,
                           tenant=tenant["id"], lead=lead, slot=slot)
