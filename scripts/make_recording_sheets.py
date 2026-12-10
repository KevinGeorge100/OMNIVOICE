"""Write one recording sheet per speaker plus the private intended-class key.

    .venv/Scripts/python.exe scripts/make_recording_sheets.py S01 S02 S03 --out recordings/sheets

Output goes under a folder you choose; keep recordings and sheets out of git (data/ and recordings/
are not committed). The key file must not be shown to labelers.
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from omnivoice.confirmation_corpus import UTTERANCES, recording_sheet, sheet_to_csv  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("speakers", nargs="+", help="speaker codes such as S01 (no real names)")
    parser.add_argument("--out", default="recordings/sheets")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261210)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for speaker in args.speakers:
        (out / f"{speaker}_sheet.csv").write_text(
            sheet_to_csv(recording_sheet(speaker, args.repetitions, args.seed)), encoding="utf8")
    with (out / "PRIVATE_intended_class_key.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["utterance_id", "class", "language", "text"])
        for u in UTTERANCES:
            writer.writerow([u["id"], u["class"], u["language"], u["text"]])
    print(f"wrote {len(args.speakers)} sheet(s) and the key to {out}")


if __name__ == "__main__":
    main()
