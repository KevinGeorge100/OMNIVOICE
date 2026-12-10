"""Score Experiment A stage 2 from a filled recording sheet (OV-066). Free: reads a CSV only.

    .venv/Scripts/python.exe scripts/analyse_experiment_a.py --in recordings/results.csv --out recordings/analysis.json

The input must come from real recordings run through the real STT; the script cannot check that.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from omnivoice.confirmation_analysis import analyse, read_rows  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    result = analyse(read_rows(Path(args.src).read_text(encoding="utf8")))
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf8")
    print(f"rows used {result['rows_used']}/{result['rows_total']}, kappa {result['labeler_kappa']}")


if __name__ == "__main__":
    main()
