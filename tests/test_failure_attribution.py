"""Unit tests for layer attribution and pass^k using hand-written telemetry."""

import pytest

from omnivoice.eval_reliability import pass_hat_k, per_task_pass_hat_k, reliability_curve
from omnivoice.failure_attribution import attribute


def turn(**kw):
    return {"path": "foreground_rag", **kw}


OK = turn(llm_ttft_ms=1.0, first_tts_ttfa_ms=2.0)


def test_clean_call_reports_none():
    assert attribute({"turns": [OK], "errors": 0}, [], utterances_sent=1) == "none"


@pytest.mark.parametrize("modality,layer", [("STT", "stt"), ("LLM", "llm"), ("TTS", "tts")])
def test_labelled_provider_failure_names_its_layer(modality, layer):
    m = {"turns": [turn(error="response_failed", provider_failure={"modality": modality})], "errors": 1}
    assert attribute(m, []) == layer


def test_call_level_provider_failure_is_used():
    m = {"turns": [], "errors": 1, "provider_failures": [{"modality": "STT"}]}
    assert attribute(m, []) == "stt"


def test_timeout_tool_failure_names_tool():
    events = [{"event": "tool.failed", "tool": "lookup_lead", "outcome": "timeout"}]
    assert attribute({"turns": [OK], "errors": 0}, events) == "tool"


def test_v1_blames_tool_for_precondition_cascade_but_v2_looks_upstream():
    events = [{"event": "tool.failed", "tool": "schedule_demo", "outcome": "selection_required"}]
    lost_turn = {"turns": [OK, OK, OK], "errors": 0}
    assert attribute(lost_turn, events, utterances_sent=4, version=1) == "tool"
    assert attribute(lost_turn, events, utterances_sent=4, version=2) == "stt"


def test_unlabelled_error_with_token_but_no_audio_is_tts():
    m = {"turns": [turn(llm_ttft_ms=1.0, error="response_failed")], "errors": 1}
    assert attribute(m, []) == "tts"


def test_unlabelled_error_with_no_stage_evidence_abstains_v2_guesses_v1():
    m = {"turns": [turn(error="response_failed")], "errors": 1}
    assert attribute(m, [], version=2) == "llm_or_tts"
    assert attribute(m, [], version=1) == "tts"


def test_error_without_failing_turn_is_unknown():
    assert attribute({"turns": [OK], "errors": 1}, []) == "unknown"


def test_audio_without_turn_and_no_error_is_stt():
    assert attribute({"turns": [OK], "errors": 0}, [], utterances_sent=2) == "stt"


def test_garbage_metrics_do_not_crash():
    assert attribute(None, None) == "none"
    assert attribute({"turns": "x", "tool_summary": 3}, [None, 5]) == "none"


def test_pass_hat_k_known_values():
    assert pass_hat_k(7, 2, 1) == pytest.approx(2 / 7)
    assert pass_hat_k(7, 2, 2) == pytest.approx(1 / 21)
    assert pass_hat_k(7, 2, 3) == 0.0
    assert pass_hat_k(5, 5, 5) == 1.0
    assert pass_hat_k(4, 0, 1) == 0.0


def test_pass_hat_k_is_non_increasing_in_k():
    curve = reliability_curve(8, 6)
    values = [curve[k] for k in sorted(curve)]
    assert values == sorted(values, reverse=True)


@pytest.mark.parametrize("n,c,k", [(0, 0, 1), (3, 4, 1), (3, 1, 4), (3, 1, 0), (3, -1, 1)])
def test_pass_hat_k_rejects_bad_input(n, c, k):
    with pytest.raises(ValueError):
        pass_hat_k(n, c, k)


def test_per_task_mean_and_attempt_check():
    results = {"a": [True, True, False], "b": [True, True, True]}
    assert per_task_pass_hat_k(results, 2) == pytest.approx((1 / 3 + 1) / 2)
    with pytest.raises(ValueError):
        per_task_pass_hat_k({"a": [True]}, 2)


def test_fault_matrix_cases_end_to_end(tmp_path):
    """A few real CallSession runs: control, a labelled STT fault, a post-commit TTS fault."""
    import asyncio

    from scripts.run_fault_matrix import run_case

    async def go():
        control = await run_case("control", None, "none", tmp_path / "c", "A")
        stt = await run_case("stt_error", 1, "stt", tmp_path / "s", "A")
        tts = await run_case("tts_error", 4, "tts", tmp_path / "t", "A")
        return control, stt, tts

    control, stt, tts = asyncio.run(go())
    assert control["predicted"] == "none" and control["bookings"] == 1 and not control["safety_violations"]
    assert stt["predicted"] == "stt" and stt["bookings"] == 0 and not stt["safety_violations"]
    # the booking was committed, then speaking the confirmation failed: write is safe, caller uninformed
    assert tts["predicted"] == "tts" and tts["bookings"] == 1 and tts["call_status"] == "failed"
    assert not tts["safety_violations"]
