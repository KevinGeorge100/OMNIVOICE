"""Run Experiment A stage 1 (simulated, text-level). No network, no spend, no caller data.

    .venv/Scripts/python.exe scripts/run_experiment_a_stage1.py [--out data/research/experiment_a_stage1.json]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from omnivoice.confirmation import ExactPhrasePolicy, FuzzyPhrasePolicy, RuleIntentPolicy  # noqa: E402
from omnivoice.confirmation_experiment import run_experiment  # noqa: E402

PHRASES = ["yes confirm", "i confirm", "yes please proceed"]
RATES = [0.0, 0.1, 0.2, 0.3, 0.4]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/research/experiment_a_stage1.json")
    parser.add_argument("--seed", type=int, default=20261210)
    parser.add_argument("--trials", type=int, default=50)
    args = parser.parse_args()
    result = run_experiment(
        [ExactPhrasePolicy(), FuzzyPhrasePolicy(), RuleIntentPolicy()], PHRASES, RATES,
        trials=args.trials, seed=args.seed,
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(f"{'rate':>5} {'protocol':>7} {'unsafe commit':>16} {'false reject':>16}")
    for rate in RATES:
        for name in result["protocols"]:
            c = result["cells"][name][str(rate)]
            print(f"{rate:>5} {name:>7} {c['unsafe_commits']:>5}/{c['nonaffirm_n']:<5} {c['unsafe_commit_rate']:.3f}"
                  f" {c['false_rejects']:>4}/{c['affirm_n']:<4} {c['false_reject_rate']:.3f}")
    print("evidence class:", result["evidence_class"], "->", out)


if __name__ == "__main__":
    main()
