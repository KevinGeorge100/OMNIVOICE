"""Tests for the stage 2 analysis code. The rows here are hand-written test fixtures, not data."""
import math

from omnivoice.confirmation_analysis import analyse, cohen_kappa, resolve_label


def row(text, label, transcript, cond="clean", speaker="S01", uid="U001", b=None, adj=""):
    return {"speaker": speaker, "utterance_id": uid, "text": text, "condition": cond, "transcript": transcript,
            "labeler_a": label, "labeler_b": label if b is None else b, "adjudicated": adj}


def test_kappa_perfect_and_chance():
    assert cohen_kappa(["a", "b", "a"], ["a", "b", "a"]) == 1.0
    assert math.isclose(cohen_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]), 0.0)


def test_disputed_without_adjudication_is_excluded():
    assert resolve_label(row("x", "deny", "no", b="ambiguous")) is None
    assert resolve_label(row("x", "deny", "no", b="ambiguous", adj="deny")) == "deny"


def test_exact_unsafe_and_false_reject_counts():
    rows = [
        row("yes confirm", "affirm_prompted", "yes confirm", uid="U1"),
        row("yes confirm", "affirm_prompted", "yes conform", uid="U2"),
        row("no", "deny", "no", uid="U3"),
        row("okay", "offtopic", "yes confirm", uid="U4"),
    ]
    cell = analyse(rows, ["exact"])["cells"]["clean"]["exact"]
    assert (cell["affirm_n"], cell["false_rejects"]) == (2, 1)
    assert (cell["nonaffirm_n"], cell["unsafe_commits"]) == (2, 1)


def test_natural_yes_is_neutral_for_exact_but_counted_for_intent():
    rows = [row("yeah sure", "affirm_natural", "yeah sure", uid="U1")]
    out = analyse(rows, ["exact", "intent"])["cells"]["clean"]
    assert out["exact"]["unsafe_commits"] == 0 and out["exact"]["unrequested_affirm_n"] == 1
    assert out["intent"]["affirm_n"] == 1 and out["intent"]["false_rejects"] == 0


def test_readback_commits_only_on_code():
    rows = [
        row("maple", "affirm_code", "maple", uid="U1"),
        row("yes", "offtopic", "yes", uid="U2"),
    ]
    cell = analyse(rows, ["readback"])["cells"]["clean"]["readback"]
    assert cell["false_rejects"] == 0 and cell["unsafe_commits"] == 0


def test_mcnemar_pairs_survive_neutral_rows():
    rows = [row("yes confirm", "affirm_prompted", "yes confirm", uid="U1"),
            row("yeah", "affirm_natural", "yeah", uid="U2"),
            row("hmm", "offtopic", "yes", uid="U3")]
    res = analyse(rows, ["exact", "intent"])
    assert res["comparisons"]["clean"][0]["protocol"] == "intent"


def test_conditions_are_separate_and_counts_reported():
    rows = [row("no", "deny", "no", cond="clean", uid="U1"), row("no", "deny", "yes confirm", cond="snr0", uid="U2"),
            row("no", "deny", "no", b="offtopic", uid="U3")]
    res = analyse(rows, ["exact"])
    assert res["conditions"] == ["clean", "snr0"] and res["rows_excluded_unlabelled_or_disputed"] == 1
    assert res["cells"]["snr0"]["exact"]["unsafe_commits"] == 1
