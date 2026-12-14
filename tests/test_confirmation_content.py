"""H-clinic simulation (OV-084): policy behaviour, registry isolation and runner determinism."""
import json
import sys

from omnivoice.confirmation import get_policy, policy_names
from omnivoice.confirmation_content import (
    CLINIC_CORPUS,
    OFFER,
    ConflictOnlyPolicy,
    ContentPolicy,
    LongIntentPolicy,
    mentions,
)
from scripts import run_h_clinic_simulation as sim

PHRASES = sim.PHRASES


def decide(policy, text):
    return policy.decide(text, True, PHRASES)


def test_mentions_reads_spoken_and_digit_times_doctors_and_days():
    said = mentions("yes friday four pm with doctor menon")
    assert said == {"times": {(4, "pm")}, "doctors": {"menon"}, "days": {"friday"}}
    assert mentions("confirm 4 pm with dr menon")["times"] == {(4, "pm")}
    assert mentions("yes") == {"times": set(), "doctors": set(), "days": set()}


def test_content_any_requires_an_echo_and_rejects_conflicts():
    policy = ContentPolicy(**OFFER, require="any")
    assert decide(policy, "yes four pm with doctor menon").accepted
    assert decide(policy, "yes friday").accepted
    assert decide(policy, "yes").reason == "no_content"          # a bare yes does not commit
    assert decide(policy, "okay").reason == "no_content"         # a listening sound does not commit
    assert decide(policy, "yes five pm").reason == "content_conflict"
    assert decide(policy, "yes four pm with doctor rao").reason == "content_conflict"
    assert decide(policy, "no four pm").reason == "no_affirmation"
    assert decide(policy, "yes not four pm").reason == "negation"
    assert decide(policy, "yes but four pm").reason == "hedge"


def test_content_all_needs_doctor_and_time():
    policy = ContentPolicy(**OFFER, require="all")
    assert decide(policy, "yes four pm with doctor menon").accepted
    assert decide(policy, "yes four pm").reason == "no_content"
    assert decide(policy, "yes doctor menon").reason == "no_content"


def test_conflict_only_ablation_still_commits_a_bare_yes():
    policy = ConflictOnlyPolicy(**OFFER)
    assert decide(policy, "yes").accepted
    assert decide(policy, "yes five pm").reason == "content_conflict"


def test_length_cap_is_the_only_change_in_the_ablation_baseline():
    shipped = get_policy("intent")
    long = LongIntentPolicy()
    text = "yes that is right doctor menon at four pm"  # nine words
    assert decide(shipped, text).reason == "too_long"
    assert decide(long, text).accepted
    assert decide(shipped, "yes sure") == decide(long, "yes sure")


def test_experimental_policies_are_not_registered_for_use():
    assert set(policy_names()) == {"exact", "fuzzy", "intent", "readback"}


def test_corpus_labels_are_known_and_wrong_content_contradicts_the_offer():
    assert {label for _, label in CLINIC_CORPUS} == {"affirm", "deny", "ambiguous", "offtopic", "wrong_content"}
    for text, label in CLINIC_CORPUS:
        if label == "wrong_content":
            said = mentions(text)
            assert (said["times"] - {(4, "pm")}) or (said["doctors"] - {"menon"}) or (said["days"] - {"friday"}), text


def test_runner_is_deterministic_and_reports_simulated(tmp_path, capsys, monkeypatch):
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    monkeypatch.setattr(sim, "TRIALS", 3)
    for out in (first, second):
        monkeypatch.setattr(sys, "argv", ["run_h_clinic_simulation.py", "--out", str(out)])
        sim.main()
    capsys.readouterr()
    a, b = json.loads(first.read_text("utf8")), json.loads(second.read_text("utf8"))
    assert a == b
    assert a["evidence_class"] == "simulated" and a["seed"] == sim.SEED
    clean = a["cells"]["content_any"]["0.0"]
    assert clean["unsafe_commits"] == 0
    assert a["false_rejects_by_reply_kind"]["0.0"]["content_any"]["affirm_bare"]["rate"] == 1.0
