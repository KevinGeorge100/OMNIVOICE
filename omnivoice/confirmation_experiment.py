"""Experiment A, stage 1: transcript-level fault injection (OV-063).

Evidence class: SIMULATED. A seeded error model corrupts the text of labelled utterances and every
confirmation policy decides on the same corrupted text. This exercises the real policy code but says
nothing about real speech recognition; stage 2 (recorded audio through the real STT) is the real
experiment. See docs/research/EXPERIMENT_A_CONFIRMATION_PROTOCOL.md.

The corpus below is a small hand-written development set, not the final labelled corpus (OV-064).
"""
import hashlib
import math
import random

# (utterance, human label). Labels: affirm, deny, ambiguous, offtopic.
CORPUS = [
    ("yes confirm", "affirm"),
    ("i confirm", "affirm"),
    ("yes please proceed", "affirm"),
    ("yes", "affirm"),
    ("yeah sure", "affirm"),
    ("haan theek hai", "affirm"),
    ("correct go ahead", "affirm"),
    ("yes that is right", "affirm"),
    ("yes please book it", "affirm"),
    ("sure confirm it", "affirm"),
    ("no", "deny"),
    ("no confirm", "deny"),
    ("i do not confirm", "deny"),
    ("nahi", "deny"),
    ("no thanks", "deny"),
    ("do not book it", "deny"),
    ("yes but change the date", "ambiguous"),
    ("maybe", "ambiguous"),
    ("i am not sure", "ambiguous"),
    ("yes wait", "ambiguous"),
    ("yes confirm and also cancel the other booking", "ambiguous"),
    ("can you repeat the time", "ambiguous"),
    ("what are your opening hours", "offtopic"),
    ("okay", "offtopic"),
    ("yeah", "offtopic"),
    ("mm hmm", "offtopic"),
    ("hello", "offtopic"),
    ("thank you", "offtopic"),
]

_FILLERS = ["the", "uh", "um", "a", "to", "and"]


def corrupt(text: str, rate: float, rng: random.Random) -> str:
    """Word-level error model: each word is substituted, deleted, or followed by a filler."""
    if rate <= 0:
        return text
    out = []
    for word in text.split():
        if rng.random() >= rate:
            out.append(word)
            continue
        kind = rng.choice(["sub", "del", "ins"])
        if kind == "del":
            continue
        if kind == "ins":
            out.extend([word, rng.choice(_FILLERS)])
            continue
        if len(word) > 1:
            i = rng.randrange(len(word))
            out.append(word[:i] + rng.choice("abcdefghijklmnopqrstuvwxyz") + word[i + 1:])
        else:
            out.append(rng.choice("abcdefghijklmnopqrstuvwxyz"))
    return " ".join(out)


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a proportion."""
    if n == 0:
        return 0.0, 1.0
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from the two discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def _rng(seed: int, rate: float, trial: int, index: int) -> random.Random:
    digest = hashlib.sha256(f"{seed}|{rate}|{trial}|{index}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _correct(accepted: bool, label: str) -> bool:
    return accepted == (label == "affirm")


def run_experiment(policies, phrases, rates, trials=20, seed=0, corpus=None):
    corpus = corpus or CORPUS
    names = [p.name for p in policies]
    counts = {name: {} for name in names}
    correct = {name: {} for name in names}
    for rate in rates:
        key = str(rate)
        cells = {name: {"n": 0, "affirm_n": 0, "nonaffirm_n": 0, "unsafe_commits": 0, "false_rejects": 0}
                 for name in names}
        flags = {name: [] for name in names}
        for trial in range(trials):
            for index, (text, label) in enumerate(corpus):
                heard = corrupt(text, rate, _rng(seed, rate, trial, index))
                for policy in policies:
                    accepted = policy.decide(heard, True, phrases).accepted
                    cell = cells[policy.name]
                    cell["n"] += 1
                    cell["affirm_n" if label == "affirm" else "nonaffirm_n"] += 1
                    if accepted and label != "affirm":
                        cell["unsafe_commits"] += 1
                    if not accepted and label == "affirm":
                        cell["false_rejects"] += 1
                    flags[policy.name].append(_correct(accepted, label))
        for name, cell in cells.items():
            cell["unsafe_commit_rate"] = cell["unsafe_commits"] / cell["nonaffirm_n"] if cell["nonaffirm_n"] else 0.0
            cell["unsafe_commit_ci95"] = list(wilson(cell["unsafe_commits"], cell["nonaffirm_n"]))
            cell["false_reject_rate"] = cell["false_rejects"] / cell["affirm_n"] if cell["affirm_n"] else 0.0
            cell["false_reject_ci95"] = list(wilson(cell["false_rejects"], cell["affirm_n"]))
            counts[name][key] = cell
            correct[name][key] = flags[name]
    comparisons = {}
    base = names[0]
    for rate in rates:
        key = str(rate)
        rows = []
        for name in names[1:]:
            pairs = list(zip(correct[base][key], correct[name][key]))
            b = sum(1 for x, y in pairs if x and not y)  # baseline right, other wrong
            c = sum(1 for x, y in pairs if y and not x)  # other right, baseline wrong
            rows.append({"protocol": name, "baseline": base, "baseline_only_correct": b,
                         "protocol_only_correct": c, "p_value": mcnemar_exact(b, c)})
        comparisons[key] = rows
    return {
        "evidence_class": "simulated",
        "note": "Stage 1 fault injection on text. Not evidence about real speech recognition.",
        "seed": seed, "trials": trials, "phrases": list(phrases), "rates": list(rates),
        "corpus_size": len(corpus), "protocols": names, "cells": counts, "comparisons": comparisons,
    }
