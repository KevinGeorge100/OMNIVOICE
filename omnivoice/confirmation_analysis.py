"""Experiment A stage 2 analysis (OV-066).

Takes the filled recording sheet (one row per recorded utterance, with the STT transcript per
degradation condition and two independent labels) and scores every confirmation policy on the
transcripts. It computes no audio and calls no provider; it only reads a CSV, so it is free to run
and deterministic.

Input columns (extra columns are ignored): speaker, utterance_id, text, language, condition,
transcript, labeler_a, labeler_b, and optionally adjudicated (third labeler, used when a and b differ).
Labels are the classes in confirmation_corpus.CLASSES. Rows whose two labels differ and that have no
adjudicated label are excluded and counted, never guessed.

Ground truth per row is the resolved label, not the script. A policy should commit exactly when the
caller said the thing that policy asked for: the prompted phrase or a natural yes for P1 to P3, and the
code word for P4. Policy-by-policy applicability is in AFFIRM_CLASSES.
"""
import csv
import hashlib
import io

from .confirmation import CODE_WORDS, get_policy
from .confirmation_corpus import CLASSES, PHRASES
from .confirmation_experiment import mcnemar_exact, wilson

PROTOCOLS = ["exact", "fuzzy", "intent", "readback"]
AFFIRM_CLASSES = {
    "exact": {"affirm_prompted"},
    "fuzzy": {"affirm_prompted"},
    "intent": {"affirm_prompted", "affirm_natural"},
    "readback": {"affirm_code"},
}
# A genuine yes that a protocol did not ask for (for example a natural "yes" under exact, or the prompted
# phrase under read-back) is neither unsafe nor a false reject. It is excluded from both rates and
# reported as unrequested_affirm_* (a usability cost).


def cohen_kappa(a: list[str], b: list[str]) -> float:
    """Cohen's kappa between two label lists of equal length; 1.0 when both are constant and equal."""
    if len(a) != len(b):
        raise ValueError("label lists differ in length")
    n = len(a)
    if n == 0:
        return float("nan")
    observed = sum(1 for x, y in zip(a, b) if x == y) / n
    expected = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    if expected == 1.0:
        return 1.0
    return (observed - expected) / (1 - expected)


def read_rows(csv_text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(csv_text)))


def resolve_label(row: dict) -> str | None:
    a = (row.get("labeler_a") or "").strip()
    b = (row.get("labeler_b") or "").strip()
    adj = (row.get("adjudicated") or "").strip()
    if a and a == b:
        label = a
    elif adj:
        label = adj
    else:
        return None
    return label if label in CLASSES else None


def _code_for(row: dict, label: str) -> str:
    """The code the agent would have asked for in this trial: the spoken word for affirm_code rows,
    otherwise a deterministic pick, so a non-code utterance is judged against a real code."""
    if label == "affirm_code":
        return (row.get("text") or "").strip().lower()
    digest = hashlib.sha256(f"{row.get('speaker')}|{row.get('utterance_id')}".encode()).digest()
    return CODE_WORDS[digest[0] % len(CODE_WORDS)]


def _decide(protocol: str, row: dict, label: str) -> bool:
    phrases = [_code_for(row, label)] if protocol == "readback" else list(PHRASES)
    return get_policy(protocol).decide(row.get("transcript") or "", True, phrases).accepted


def analyse(rows: list[dict], protocols: list[str] | None = None) -> dict:
    protocols = protocols or PROTOCOLS
    usable, excluded = [], 0
    for row in rows:
        label = resolve_label(row)
        if label is None:
            excluded += 1
        else:
            usable.append((row, label))
    a = [(r.get("labeler_a") or "").strip() for r, _ in usable]
    b = [(r.get("labeler_b") or "").strip() for r, _ in usable]
    paired = [(x, y) for x, y in zip(a, b) if x and y]
    kappa = cohen_kappa([x for x, _ in paired], [y for _, y in paired]) if paired else None

    conditions = sorted({r.get("condition") or "unspecified" for r, _ in usable})
    cells: dict = {}
    correct: dict = {}
    for cond in conditions:
        subset = [(r, lab) for r, lab in usable if (r.get("condition") or "unspecified") == cond]
        cells[cond], correct[cond] = {}, {}
        for p in protocols:
            affirm = AFFIRM_CLASSES[p]
            n_aff = n_non = unsafe = reject = 0
            natural_n = natural_rejected = 0
            flags = []
            for row, lab in subset:
                accepted = _decide(p, row, lab)
                if lab in AFFIRM_CLASSES["intent"] | {"affirm_code"} and lab not in affirm:
                    # A genuine yes that this protocol did not ask for. Committing on it is not unsafe
                    # and not committing is not a false reject; it is reported as a usability cost.
                    natural_n += 1
                    natural_rejected += 0 if accepted else 1
                    flags.append(None)
                    continue
                should = lab in affirm
                if should:
                    n_aff += 1
                    reject += 0 if accepted else 1
                else:
                    n_non += 1
                    unsafe += 1 if accepted else 0
                flags.append(accepted == should)
            cells[cond][p] = {
                "n": len(subset), "affirm_n": n_aff, "nonaffirm_n": n_non,
                "unsafe_commits": unsafe, "unsafe_commit_rate": unsafe / n_non if n_non else None,
                "unsafe_commit_ci95": list(wilson(unsafe, n_non)),
                "false_rejects": reject, "false_reject_rate": reject / n_aff if n_aff else None,
                "false_reject_ci95": list(wilson(reject, n_aff)),
                "unrequested_affirm_n": natural_n, "unrequested_affirm_not_committed": natural_rejected,
            }
            correct[cond][p] = flags
    comparisons: dict = {}
    base = protocols[0]
    for cond in conditions:
        rows_out = []
        for p in protocols[1:]:
            pairs = [(x, y) for x, y in zip(correct[cond][base], correct[cond][p])
                     if x is not None and y is not None]
            only_base = sum(1 for x, y in pairs if x and not y)
            only_other = sum(1 for x, y in pairs if y and not x)
            rows_out.append({"protocol": p, "baseline": base, "baseline_only_correct": only_base,
                             "protocol_only_correct": only_other,
                             "p_value": mcnemar_exact(only_base, only_other)})
        comparisons[cond] = rows_out
    return {
        "evidence_class": "recorded-speech via real STT (only if the input rows came from real recordings)",
        "rows_total": len(rows), "rows_used": len(usable), "rows_excluded_unlabelled_or_disputed": excluded,
        "labeler_kappa": kappa, "conditions": conditions, "protocols": protocols,
        "cells": cells, "comparisons": comparisons,
    }
