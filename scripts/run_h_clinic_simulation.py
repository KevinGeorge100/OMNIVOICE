"""Simulated test of hypothesis H-clinic (OV-084): does a confirmation that must restate the
booking content lower unsafe commits compared with a bare "yes"?

Evidence class: SIMULATED. The seeded word-level error model from Experiment A stage 1 corrupts the
text of hand-written labelled replies; every policy decides on the same corrupted text. This says
nothing about real speech recognition, real callers or real clinics. No network, no spend, no caller
data. The seed and rates are fixed in this file before the run and were not tuned.

    .venv/Scripts/python.exe scripts/run_h_clinic_simulation.py [--out data/research/h_clinic_simulation.json]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from omnivoice.confirmation import ExactPhrasePolicy, RuleIntentPolicy  # noqa: E402
from omnivoice.confirmation_content import (  # noqa: E402
    CLINIC_CORPUS,
    OFFER,
    ConflictOnlyPolicy,
    ContentPolicy,
    LongIntentPolicy,
    mentions,  # noqa: E402
)
from omnivoice.confirmation_experiment import _rng, corrupt, run_experiment, wilson  # noqa: E402

PHRASES = ["yes confirm", "i confirm", "yes please proceed"]
RATES = [0.0, 0.1, 0.2, 0.3, 0.4]
SEED = 20261214
TRIALS = 50


def policies():
    # the bare-"yes" rule is listed first and is the McNemar baseline
    return [
        RuleIntentPolicy(),
        LongIntentPolicy(),
        ConflictOnlyPolicy(**OFFER),
        ContentPolicy(**OFFER, require="any"),
        ContentPolicy(**OFFER, require="all"),
        ExactPhrasePolicy(),
    ]


def unsafe_by_label(pols, seed, trials, rates):
    """Unsafe commits split by the label of the reply that was wrongly accepted."""
    labels = sorted({label for _, label in CLINIC_CORPUS if label != "affirm"})
    out = {}
    for rate in rates:
        cell = {p.name: {label: [0, 0] for label in labels} for p in pols}
        for trial in range(trials):
            for index, (text, label) in enumerate(CLINIC_CORPUS):
                if label == "affirm":
                    continue
                heard = corrupt(text, rate, _rng(seed, rate, trial, index))
                for p in pols:
                    cell[p.name][label][1] += 1
                    cell[p.name][label][0] += p.decide(heard, True, PHRASES).accepted
        out[str(rate)] = {
            name: {label: {"unsafe": a, "n": n, "rate": round(a / n, 4),
                           "wilson95": [round(x, 4) for x in wilson(a, n)]}
                   for label, (a, n) in per.items()}
            for name, per in cell.items()
        }
    return out


def false_rejects_by_kind(pols, seed, trials, rates):
    """Genuine consents rejected, split into bare replies and replies that restate the booking."""
    def kind(text):
        said = mentions(text)
        return "affirm_echoing" if any(said.values()) else "affirm_bare"

    out = {}
    for rate in rates:
        cell = {p.name: {"affirm_bare": [0, 0], "affirm_echoing": [0, 0]} for p in pols}
        for trial in range(trials):
            for index, (text, label) in enumerate(CLINIC_CORPUS):
                if label != "affirm":
                    continue
                heard = corrupt(text, rate, _rng(seed, rate, trial, index))
                for p in pols:
                    cell[p.name][kind(text)][1] += 1
                    cell[p.name][kind(text)][0] += not p.decide(heard, True, PHRASES).accepted
        out[str(rate)] = {
            name: {k: {"rejected": a, "n": n, "rate": round(a / n, 4),
                       "wilson95": [round(x, 4) for x in wilson(a, n)]} for k, (a, n) in per.items()}
            for name, per in cell.items()
        }
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/research/h_clinic_simulation.json")
    args = parser.parse_args()
    pols = policies()
    result = run_experiment(pols, PHRASES, RATES, trials=TRIALS, seed=SEED, corpus=CLINIC_CORPUS)
    result["evidence_class"] = "simulated"
    result["hypothesis"] = "H-clinic: content-bearing confirmation lowers unsafe commits vs a bare yes"
    result["offer"] = OFFER
    result["baseline_for_mcnemar"] = pols[0].name
    result["unsafe_commits_by_label"] = unsafe_by_label(pols, SEED, TRIALS, RATES)
    result["false_rejects_by_reply_kind"] = false_rejects_by_kind(pols, SEED, TRIALS, RATES)
    result["limits"] = [
        "hand-written corpus of %d replies written by the developer who also wrote the policy" % len(CLINIC_CORPUS),
        "word-level error model, not real speech recognition; real errors are correlated and acoustic",
        "trials repeat the same %d replies, so they are not independent callers" % len(CLINIC_CORPUS),
        "a policy that rejects more also frustrates callers; false-reject rate is the cost, not a win",
    ]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(f"{'rate':>5} {'policy':>22} {'unsafe commit':>16} {'false reject':>16}")
    for rate in RATES:
        for name in result["protocols"]:
            c = result["cells"][name][str(rate)]
            print(f"{rate:>5} {name:>22} {c['unsafe_commits']:>5}/{c['nonaffirm_n']:<5} {c['unsafe_commit_rate']:.3f}"
                  f" {c['false_rejects']:>4}/{c['affirm_n']:<4} {c['false_reject_rate']:.3f}")
    print("evidence class:", result["evidence_class"], "->", out)


if __name__ == "__main__":
    main()
