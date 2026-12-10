"""Experiment A stage 2 runner (OV-065): degrade recordings and transcribe them through the real STT.

Default is a DRY RUN: it counts files and STT calls and sends nothing. Paid calls need --execute AND
--confirm-calls N, where N must equal the number of calls printed by the dry run. Run the dry run first
and get the owner's approval for that number.

    .venv/Scripts/python.exe scripts/run_experiment_a_stage2.py --sheet recordings/S01_sheet.csv --audio-dir recordings/audio --out recordings/S01_results.csv
"""
import argparse
import asyncio
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from omnivoice.audio_degrade import CONDITIONS, degrade  # noqa: E402


def plan(rows: list[dict], audio_dir: Path, conditions: list[str]) -> tuple[list[tuple[dict, str]], list[str]]:
    jobs, missing = [], []
    for row in rows:
        if not (audio_dir / row["audio_file"]).is_file():
            missing.append(row["audio_file"])
            continue
        jobs.extend((row, c) for c in conditions)
    return jobs, missing


async def run(jobs, audio_dir: Path, transcribe, seed: int = 0) -> list[dict]:
    results = []
    for row, cond in jobs:
        wav = degrade((audio_dir / row["audio_file"]).read_bytes(), cond, seed)
        transcript = await transcribe(wav)
        results.append({**row, "condition": cond, "transcript": transcript.text})
    return results


async def _main(args) -> None:
    rows = list(csv.DictReader(Path(args.sheet).open(encoding="utf8")))
    conditions = args.conditions.split(",")
    jobs, missing = plan(rows, Path(args.audio_dir), conditions)
    print(f"sheet rows {len(rows)}, recordings found {len(rows) - len(missing)}, missing {len(missing)}")
    print(f"STT calls this run would make: {len(jobs)} (conditions: {', '.join(conditions)})")
    if not args.execute:
        print("DRY RUN: nothing sent.")
        return
    if args.confirm_calls != len(jobs):
        raise SystemExit(f"refusing: --confirm-calls must equal {len(jobs)}")
    from omnivoice.config import Settings
    from omnivoice.providers import GnaniSTT
    stt = GnaniSTT(Settings())
    await stt.open()
    try:
        results = await run(jobs, Path(args.audio_dir), stt.transcribe_wav, args.seed)
    finally:
        await stt.close()
    fields = list(rows[0]) + ["condition", "transcript"]
    with Path(args.out).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(results)
    print(f"wrote {len(results)} rows to {args.out}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--audio-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--confirm-calls", type=int, default=-1)
    asyncio.run(_main(ap.parse_args()))


if __name__ == "__main__":
    main()
