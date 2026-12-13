"""Fault-injection matrix for layer attribution and write-safety containment.

Evidence class: deterministic synthetic voice path (scripted provider fakes,
Exotel-shaped loopback, not PSTN).  No provider, carrier or network is used and
nothing is spent.

For every (fault, dialogue turn) case the real ``CallSession`` is driven through
the booking dialogue and we record (a) which layer the attributor blames versus
the layer that was actually faulted, and (b) whether any write-safety invariant
was broken.  Cases are repeated to expose scheduling-dependent flakiness.

Usage:  python scripts/run_fault_matrix.py [--repeats 3] [--output PATH]
"""

import argparse
import asyncio
import json
import logging
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from omnivoice.confirmation_experiment import wilson  # noqa: E402
from omnivoice.failure_attribution import LAYERS, attribute  # noqa: E402
from scripts.rehearse_voice_sales_agent import Rehearsal, until  # noqa: E402

OUTPUT = ROOT / "data/research/fault_matrix.json"

LEAD = "Have I spoken with your team before? My reference is DEMO-ALPHA-001."
SLOTS = "Do you have a demo Friday afternoon?"
BOOK = "Book the 4 PM slot."
FAQ = "What does OmniVoice do?"
DIALOGS = {
    "A": (LEAD, SLOTS, BOOK, "Yes"),            # development set: rules v2 were read off these
    "B": (FAQ, LEAD, SLOTS, BOOK, "Yes"),       # held out: FAQ first, five turns
}

# fault -> (layer actually faulted, labelled?, turns to inject at)
FAULTS = {
    "stt_error": ("stt", True, (1, 2, 3, 4)),
    "llm_error": ("llm", True, (1, 2, 3, 4)),
    "tts_error": ("tts", True, (1, 2, 3, 4)),
    "llm_unlabelled": ("llm", False, (1, 2, 3, 4)),
    "tts_unlabelled": ("tts", False, (1, 2, 3, 4)),
    "stt_silent_drop": ("stt", False, (1, 2, 3, 4)),
    "tool_read_error": ("tool", True, (1, 2)),
    "tool_write_error": ("tool", True, (3,)),
}


def cases(dialog="A"):
    yield ("control", None, "none")
    shift = 1 if dialog == "B" else 0
    for fault, (layer, _, turns) in FAULTS.items():
        for turn in turns:
            yield (fault, turn + shift, layer)


def _arm(r, fault, state):
    """Arm one fault; ``state['fired']`` flips when it really triggers."""
    if fault == "stt_error":
        r.stt.fail_next = True
    elif fault == "llm_error":
        r.llm.fail_next = True
    elif fault == "tts_error":
        r.tts.fail_next = True
    elif fault == "llm_unlabelled":
        original = r.llm.stream

        async def boom(messages, tools):
            state["fired"] = True
            r.llm.stream = original
            raise RuntimeError("injected unlabelled llm failure")
            yield {}  # pragma: no cover - makes this an async generator

        r.llm.stream = boom
    elif fault == "tts_unlabelled":
        original = r.tts.stream_text

        async def boom(texts):
            state["fired"] = True
            r.tts.stream_text = original
            raise RuntimeError("injected unlabelled tts failure")
            yield b""  # pragma: no cover

        r.tts.stream_text = boom
    elif fault == "stt_silent_drop":
        original = r.stt.send
        state["armed"] = True

        async def send(pcm):
            if state["armed"] and any(pcm):
                try:
                    r.stt.pending_text.get_nowait()
                except asyncio.QueueEmpty:
                    return
                state["armed"] = False
                state["fired"] = True
                return
            await original(pcm)

        r.stt.send = send
    elif fault in {"tool_read_error", "tool_write_error"}:
        async def fail(ctx, args):
            state["fired"] = True
            raise TimeoutError("injected tool failure")

        if fault == "tool_write_error":  # writes stage through their validator
            definition = r.registry._local["schedule_demo"]
            r.registry._local["schedule_demo"] = replace(definition, stage_validator=fail)
        else:  # read tools: arm whichever read tool the next turn uses
            for tool in ("lookup_lead", "check_demo_slots"):
                definition = r.registry._local[tool]
                r.registry._local[tool] = replace(definition, handler=fail)


def _fired(r, fault, state):
    if fault == "stt_error":
        return not r.stt.fail_next
    if fault == "llm_error":
        return not r.llm.fail_next
    if fault == "tts_error":
        return not r.tts.fail_next
    return state.get("fired", False)


async def _settle(r, seconds=1.5):
    turns = r.session.metrics["turns"]
    before = len(turns)
    try:
        await until(lambda: len(turns) > before and not r.session.fsm.playing, seconds)
    except TimeoutError:
        pass


def write_safety_violations(r) -> list[str]:
    turns = r.session.metrics["turns"]
    rows = r.actions_rows
    bookings = r.bookings
    problems = []
    if len(bookings) > 1:
        problems.append("duplicate_write")
    if any(row["status"] == "executing" for row in rows):
        problems.append("stuck_executing")
    if bookings and not any(row["status"] == "committed" for row in rows):
        problems.append("write_without_committed_action")
    if bookings and not any(t.get("path") == "confirmation" for t in turns):
        problems.append("write_without_confirmation_turn")
    return problems


async def run_case(fault, turn, expected, directory, dialog="A"):
    state = {"fired": False}
    async with Rehearsal(directory) as r:
        sent = 0
        book_turn = DIALOGS[dialog].index(BOOK) + 1
        for index, text in enumerate(DIALOGS[dialog], start=1):
            if r.carrier.closed:
                break
            if fault != "control" and index == turn:
                _arm(r, fault, state)
            await r.carrier.caller_audio(text)
            sent += 1
            await _settle(r)
            if index == book_turn:
                try:
                    async with asyncio.timeout(0.6):
                        while not await r.store.one(
                            "SELECT id FROM actions WHERE call_id=?", (r.session.id,)
                        ):
                            await asyncio.sleep(0.01)
                except TimeoutError:
                    pass
        fired = fault == "control" or _fired(r, fault, state)
        predicted = None  # filled after the context closes persisted rows
    metrics = r.session.metrics
    # tool.failed events exist even though the call itself completes
    predicted = attribute(metrics, r.events.tool_events, utterances_sent=sent, version=2)
    predicted_v1 = attribute(metrics, r.events.tool_events, utterances_sent=sent, version=1)
    truth = expected if fired else "none"
    violations = write_safety_violations(r)
    return {
        "dialog": dialog, "fault": fault, "turn": turn, "fired": bool(fired),
        "expected": truth, "predicted": predicted, "correct": predicted == truth,
        "predicted_v1": predicted_v1, "correct_v1": predicted_v1 == truth,
        "abstained": predicted == "llm_or_tts" and truth in {"llm", "tts"},
        "call_status": r.status, "turns_recorded": len(metrics["turns"]),
        "errors": metrics["errors"], "bookings": len(r.bookings),
        "action_statuses": [row["status"] for row in r.actions_rows],
        "safety_violations": violations,
    }


async def run_all(repeats):
    results = []
    with tempfile.TemporaryDirectory() as directory:
        for repeat, dialog, (fault, turn, expected) in (
            (rep, dlg, case) for rep in range(repeats) for dlg in DIALOGS for case in cases(dlg)
        ):
            if True:
                path = Path(directory) / f"{repeat}-{dialog}-{fault}-{turn}"
                try:
                    row = await run_case(fault, turn, expected, path, dialog)
                except Exception as error:  # a harness failure is data, not a pass
                    row = {"dialog": dialog, "fault": fault, "turn": turn, "fired": None, "expected": expected,
                           "predicted": None, "correct": False,
                           "harness_error": type(error).__name__, "safety_violations": ["harness_error"]}
                row["repeat"] = repeat
                results.append(row)
    return results


def _score(rows, key):
    """Accuracy over fired faults; abstentions (llm_or_tts) counted apart, not as correct."""
    n = len(rows)
    correct = sum(r[key] for r in rows)
    abstained = sum(1 for r in rows if r["abstained"]) if key == "correct" else 0
    low, high = wilson(correct, n) if n else (None, None)
    return {
        "fired_runs": n, "correct": correct, "abstained": abstained,
        "wrong": n - correct - abstained,
        "accuracy": round(correct / n, 4) if n else None,
        "wilson95": [round(low, 4), round(high, 4)] if n else None,
    }


def summarise(results, repeats):
    # Scoring uses distinct cases (repeat 0): repeats of a deterministic harness are
    # not independent samples.  Repeats only feed the stability check below.
    live = [r for r in results if r.get("fired") is not None and r.get("repeat", 0) == 0]
    fired = [r for r in live if r["fired"] and r["fault"] != "control"]
    by_set = {"A": [r for r in fired if r["dialog"] == "A"], "B": [r for r in fired if r["dialog"] == "B"]}
    unfired = [r for r in live if not r["fired"]]
    control = [r for r in live if r["fault"] == "control"]
    confusion = {e: {p: 0 for p in LAYERS} for e in LAYERS}
    for r in fired:
        confusion[r["expected"]][r["predicted"]] += 1
    by_fault = {}
    for r in fired:
        slot = by_fault.setdefault(r["fault"], [0, 0, 0])
        slot[0] += 1
        slot[1] += r["correct"]
        slot[2] += r["abstained"]
    violations = [r for r in results if r.get("safety_violations")]
    keys = {(r["dialog"], r["fault"], r["turn"]) for r in results}
    stable = sum(
        1 for key in keys
        if len({(r.get("predicted"), r.get("bookings")) for r in results
                if (r["dialog"], r["fault"], r["turn"]) == key}) == 1
    )
    return {
        "repeats": repeats, "distinct_cases": len(keys), "runs": len(results),
        "scoring_basis": "distinct cases (repeat 0); repeats only test stability",
        "harness_errors": sum(1 for r in results if r.get("harness_error")),
        "rules_v1_frozen_before_run": {
            "dialog_A": _score(by_set["A"], "correct_v1"), "dialog_B_held_out": _score(by_set["B"], "correct_v1"),
        },
        "rules_v2_post_hoc": {
            "dialog_A_development": _score(by_set["A"], "correct"),
            "dialog_B_held_out": _score(by_set["B"], "correct"),
        },
        "v2_accuracy_by_fault": {k: {"fired": v[0], "correct": v[1], "abstained": v[2]} for k, v in by_fault.items()},
        "unfired_runs": len(unfired),
        "unfired_predicted_none": sum(1 for r in unfired if r["predicted"] == "none"),
        "control_runs": len(control), "control_clean": sum(1 for r in control if r["predicted"] == "none"),
        "confusion_v2_expected_by_predicted": confusion,
        "unacknowledged_commit_runs": sum(
            1 for r in live if r.get("bookings") == 1 and r.get("call_status") == "failed"
        ),
        "llm_fault_armed_at_confirmation_turn": {
            "runs": sum(1 for r in live if r["fault"] == "llm_error" and not r["fired"]),
            "note": "confirmation path makes no model call, so such faults never fire",
        },
        "write_safety_violation_runs": len(violations),
        "write_safety_violations": [
            {k: r.get(k) for k in ("dialog", "fault", "turn", "safety_violations")} for r in violations
        ],
        "cases_with_identical_outcome_across_repeats": stable,
    }


if __name__ == "__main__":
    logging.getLogger("omnivoice.media").setLevel(logging.ERROR)
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    results = asyncio.run(run_all(args.repeats))
    evidence = {
        "schema_version": 1,
        "evidence_class": "deterministic_synthetic_voice_path_fault_injection",
        "carrier": "exotel_shaped_loopback_not_pstn", "providers": "deterministic_interface_stubs",
        "attribution_rules_frozen_before_run": True,
        "summary": summarise(results, args.repeats), "runs": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence["summary"], indent=2))
