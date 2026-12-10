"""Experiment A stage 1 harness (OV-063).

Evidence class: SIMULATED. Text is corrupted by a seeded error model; no audio, STT, provider
or carrier is involved. These tests check the harness, not the real world.
"""
import json
import math

from omnivoice.confirmation import ExactPhrasePolicy, FuzzyPhrasePolicy, RuleIntentPolicy
from omnivoice.confirmation_experiment import (
    CORPUS,
    corrupt,
    mcnemar_exact,
    run_experiment,
    wilson,
)

PHRASES = ["yes confirm", "i confirm", "yes please proceed"]
POLICIES = [ExactPhrasePolicy(), FuzzyPhrasePolicy(), RuleIntentPolicy()]


def test_corpus_has_all_labels_and_no_duplicates():
    labels = {label for _, label in CORPUS}
    assert labels == {"affirm", "deny", "ambiguous", "offtopic"}
    texts = [t for t, _ in CORPUS]
    assert len(texts) == len(set(texts))
    assert sum(1 for _, label in CORPUS if label == "affirm") >= 8


def test_corrupt_is_deterministic_and_rate_zero_is_identity():
    import random
    text = "yes please proceed with the booking"
    assert corrupt(text, 0.0, random.Random(1)) == text
    assert corrupt(text, 0.5, random.Random(5)) == corrupt(text, 0.5, random.Random(5))
    assert any(corrupt(text, 0.9, random.Random(s)) != text for s in range(5))


def test_wilson_interval_known_values():
    low, high = wilson(0, 300)
    assert low == 0.0 and 0.011 < high < 0.014  # about 3/n
    low, high = wilson(50, 100)
    assert 0.40 < low < 0.41 and 0.59 < high < 0.60
    assert wilson(0, 0) == (0.0, 1.0)


def test_mcnemar_exact_known_values():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(5, 5) == 1.0
    assert math.isclose(mcnemar_exact(0, 10), 2 * 0.5**10, rel_tol=1e-9)
    assert mcnemar_exact(1, 9) < 0.03


def test_zero_noise_exact_has_no_unsafe_commits_and_accepts_only_listed_phrases():
    result = run_experiment(POLICIES, PHRASES, rates=[0.0], trials=2, seed=3)
    cell = result["cells"]["exact"]["0.0"]
    assert cell["unsafe_commits"] == 0
    assert cell["false_rejects"] >= 0 and cell["affirm_n"] > 0


def test_results_are_reproducible_for_a_seed_and_labelled_simulated():
    one = run_experiment(POLICIES, PHRASES, rates=[0.0, 0.2], trials=3, seed=11)
    two = run_experiment(POLICIES, PHRASES, rates=[0.0, 0.2], trials=3, seed=11)
    assert one == two
    assert one["evidence_class"] == "simulated"
    assert one["seed"] == 11 and set(one["protocols"]) == {"exact", "fuzzy", "intent"}
    json.dumps(one)  # serialisable


def test_pairing_every_protocol_sees_the_same_utterances():
    result = run_experiment(POLICIES, PHRASES, rates=[0.3], trials=2, seed=2)
    ns = {name: result["cells"][name]["0.3"]["n"] for name in result["protocols"]}
    assert len(set(ns.values())) == 1 and next(iter(ns.values())) > 0


def test_intent_policy_shows_its_known_hazard_on_the_corpus():
    result = run_experiment(POLICIES, PHRASES, rates=[0.0], trials=1, seed=1)
    assert result["cells"]["intent"]["0.0"]["unsafe_commits"] > 0  # backchannels counted as agreement
    assert result["cells"]["exact"]["0.0"]["unsafe_commits"] == 0


def test_comparisons_include_pairwise_mcnemar_against_exact():
    result = run_experiment(POLICIES, PHRASES, rates=[0.2], trials=4, seed=4)
    comparison = result["comparisons"]["0.2"]
    assert {c["protocol"] for c in comparison} == {"fuzzy", "intent"}
    for c in comparison:
        assert 0.0 <= c["p_value"] <= 1.0
