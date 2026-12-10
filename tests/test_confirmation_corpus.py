"""Recording script for Experiment A stage 2 (OV-064). Evidence class: tooling tests only."""
import csv
import io

from omnivoice.confirmation import ExactPhrasePolicy
from omnivoice.confirmation_corpus import (
    CLASSES,
    PHRASES,
    UTTERANCES,
    recording_sheet,
    sheet_to_csv,
)


def test_ids_are_unique_and_classes_are_known():
    ids = [u["id"] for u in UTTERANCES]
    assert len(ids) == len(set(ids))
    assert {u["class"] for u in UTTERANCES} <= set(CLASSES)
    assert set(CLASSES) == {"affirm_prompted", "affirm_code", "affirm_natural", "deny", "ambiguous", "offtopic"}
    assert {u["language"] for u in UTTERANCES} == {"en", "hinglish"}


def test_every_class_and_language_has_enough_items():
    for cls in CLASSES:
        assert sum(1 for u in UTTERANCES if u["class"] == cls) >= (3 if cls == "affirm_prompted" else 6), cls
    for lang in ("en", "hinglish"):
        assert sum(1 for u in UTTERANCES if u["language"] == lang) >= 15


def test_prompted_affirmations_are_exactly_the_configured_phrases():
    policy = ExactPhrasePolicy()
    for u in UTTERANCES:
        accepted = policy.decide(u["text"], True, PHRASES).accepted
        if u["class"] == "affirm_prompted":
            assert accepted, u
        elif u["class"] == "affirm_code":
            assert not accepted, u  # a code word is not a configured phrase
        else:
            assert not accepted, u  # nothing else may equal a configured phrase


def test_sheet_is_deterministic_per_speaker_and_covers_every_utterance_per_repetition():
    one = recording_sheet("S01", repetitions=3, seed=5)
    assert one == recording_sheet("S01", repetitions=3, seed=5)
    assert one != recording_sheet("S02", repetitions=3, seed=5)
    assert len(one) == 3 * len(UTTERANCES)
    for rep in (1, 2, 3):
        assert sorted(r["utterance_id"] for r in one if r["repetition"] == rep) == sorted(u["id"] for u in UTTERANCES)
    assert [r["order"] for r in one] == list(range(1, len(one) + 1))


def test_csv_has_blank_label_columns_and_no_personal_fields():
    text = sheet_to_csv(recording_sheet("S01", repetitions=1, seed=1))
    rows = list(csv.DictReader(io.StringIO(text)))
    assert rows and {"labeler_a", "labeler_b", "audio_file", "speaker"} <= set(rows[0])
    assert all(r["labeler_a"] == "" and r["labeler_b"] == "" for r in rows)
    forbidden = {"name", "email", "phone", "age", "address"}
    assert not forbidden & set(rows[0])
    assert all(r["audio_file"].endswith(".wav") and r["speaker"] == "S01" for r in rows)
    assert len({r["audio_file"] for r in rows}) == len(rows)
