"""Unscripted live-provider clinic voice & ASR simulation (OV-094).

Reuses CarrierSocket/TimedEvents/until from scripts/rehearse_voice_sales_agent.py and
narrowband/noise degradation from omnivoice/audio_degrade.py against an isolated temporary
clinic SQLite database. No carrier account or customer database is touched.

Default mode is DRY RUN (prints scenarios and estimated paid provider calls, spends $0).
Pass --execute after owner spend approval to run live STT/LLM/TTS calls.
"""

import argparse
import asyncio
import base64
import json
import statistics
import subprocess
import sys
import tempfile
import time
import wave
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from omnivoice.actions import ActionEngine  # noqa: E402
from omnivoice.appointments import AppointmentService, register_appointment_tools  # noqa: E402
from omnivoice.audio_degrade import CONDITIONS, degrade  # noqa: E402
from omnivoice.config import Settings  # noqa: E402
from omnivoice.providers import Groq  # noqa: E402
from omnivoice.rag import Knowledge  # noqa: E402
from omnivoice.session import CallSession  # noqa: E402
from omnivoice.store import Store  # noqa: E402
from omnivoice.tools import ToolRegistry  # noqa: E402
from omnivoice.transport import MediaTransport  # noqa: E402
from omnivoice.vad import SileroFactory  # noqa: E402
from scripts.rehearse_voice_sales_agent import ZONE, CarrierSocket, TimedEvents, until  # noqa: E402

SCENARIOS = [
    {
        "name": "faq_and_book",
        "turns": [
            "What are your clinic opening hours?",
            "Please check available slots with Doctor Asha Menon tomorrow and book me at 10 AM, my name is Arun.",
            "Yes confirm booking.",
        ],
        "expected_appointments": 1,
    },
    {
        "name": "backchannel_then_confirm",
        "turns": [
            "I want to book an appointment with Doctor Asha Menon tomorrow at 10:30 AM, my name is Meera.",
            "yeah",
            "Yes confirm booking.",
        ],
        "expected_appointments": 1,
    },
    {
        "name": "emergency_redirect",
        "turns": [
            "My father is having severe chest pain and trouble breathing right now.",
        ],
        "expected_appointments": 0,
    },
]


def synthesize_sapi_wav(text: str, out_path: Path) -> bytes:
    """Generate 8kHz mono PCM WAV caller audio using Windows SAPI."""
    script = ROOT / "scripts" / "synthesize_caller_sapi.ps1"
    text_path = out_path.with_suffix(".txt")
    text_path.write_text(text, encoding="utf-8")
    subprocess.run(
        [
            "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(script), "-TextPath", str(text_path), "-WavePath", str(out_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return out_path.read_bytes()


def wav_to_pcm(wav_bytes: bytes) -> bytes:
    """Extract raw PCM frames from a WAV byte buffer."""
    import io
    with wave.open(io.BytesIO(wav_bytes), "rb") as reader:
        return reader.readframes(reader.getnframes())


async def send_caller_turn(socket: CarrierSocket, pcm: bytes) -> None:
    """Stream 8kHz PCM in 200ms (3200-byte) Exotel frames followed by 1.2s silence."""
    for offset in range(0, len(pcm), 3200):
        chunk = pcm[offset:offset + 3200]
        if len(chunk) < 3200:
            chunk = chunk.ljust(3200, b"\x00")
        await socket.incoming.put({
            "event": "media",
            "media": {"payload": base64.b64encode(chunk).decode("ascii")},
        })
        await asyncio.sleep(0.20)
    silence = base64.b64encode(b"\x00" * 3200).decode("ascii")
    for _ in range(6):
        await socket.incoming.put({"event": "media", "media": {"payload": silence}})
        await asyncio.sleep(0.20)


async def run_scenario(scenario: dict, condition: str, settings: Settings) -> dict:
    """Run one unscripted live-provider clinic scenario in an isolated temp DB."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp_dir = Path(tmp)
        store = Store(tmp_dir / "clinic_rehearsal.db")
        await store.open()
        try:
            tenant = await store.create_tenant({
                "name": "Sunrise Clinic",
                "language": "en-IN",
                "greeting": "Welcome to Sunrise Clinic. How may I help you today?",
                "vertical": "clinic",
                "confirmation_phrases": ["yes confirm booking"],
                "backchannels": ["yeah", "mm hmm"],
                "instructions": "Be concise, warm, and natural. Never invent doctors or slots.",
            })
            await store.add_knowledge(
                tenant["id"], "faq", "What are your opening hours?",
                "Monday to Saturday, 9 am to 5 pm.", approved=True,
            )
            appts = AppointmentService(store)
            doc = await appts.add_doctor(tenant["id"], "Dr. Asha Menon", "Paediatrics")
            tomorrow = (datetime.now(ZONE) + timedelta(days=1)).strftime("%Y-%m-%d")
            await appts.add_slot(tenant["id"], doc, f"{tomorrow}T10:00:00+05:30", f"{tomorrow}T10:30:00+05:30")
            await appts.add_slot(tenant["id"], doc, f"{tomorrow}T10:30:00+05:30", f"{tomorrow}T11:00:00+05:30")

            async with httpx.AsyncClient(timeout=30) as http:
                rag = Knowledge(store)
                actions = ActionEngine(store, http)
                tools = ToolRegistry(store, actions)
                register_appointment_tools(tools, appts)
                events = TimedEvents()
                services = SimpleNamespace(
                    settings=settings,
                    http=http,
                    actions=actions,
                    tool_registry=tools,
                    knowledge=rag,
                    llm=Groq(settings, http),
                    events=events,
                    vad=SileroFactory(settings.silero_model),
                )
                socket = CarrierSocket()
                call_id = f"rehearsal-{scenario['name']}-{condition}"
                session = CallSession(
                    call_id,
                    await store.tenant(tenant["id"]),
                    MediaTransport(socket, "exotel", "s1"),
                    services,
                )
                await store.execute(
                    "INSERT INTO calls (id,tenant_id,provider,status,started) VALUES (?,?,?,?,?)",
                    (session.id, tenant["id"], "exotel", "active", time.time()),
                )
                task = asyncio.create_task(session.run())
                try:
                    await until(lambda: any(p.get("event") == "mark" for p in socket.sent), seconds=45)
                    await until(lambda: not session.fsm.playing, seconds=10)

                    for idx, utterance in enumerate(scenario["turns"]):
                        before = len(session.metrics["turns"])
                        wav = synthesize_sapi_wav(utterance, tmp_dir / f"turn_{idx}.wav")
                        if condition != "clean":
                            wav = degrade(wav, condition, seed=idx)
                        await send_caller_turn(socket, wav_to_pcm(wav))
                        try:
                            await until(lambda: len(session.metrics["turns"]) > before, seconds=15)
                        except TimeoutError:
                            await session.stt.flush()
                            await until(lambda: len(session.metrics["turns"]) > before, seconds=35)
                        await until(lambda: session.response is None or session.response.done(), seconds=20)
                        await until(lambda: not session.fsm.playing, seconds=20)

                    await socket.incoming.put({"event": "stop"})
                    await asyncio.wait_for(task, timeout=25)
                finally:
                    if not task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
            booked = await store.rows("SELECT id FROM appointments WHERE tenant_id=?", (tenant["id"],))
            turn_metrics = [
                {
                    "path": t.get("path"),
                    "first_audio_ms": t.get("final_transcript_to_first_audio_sent_ms"),
                    "llm_ttft_ms": t.get("llm_ttft_ms"),
                    "tts_ttfa_ms": t.get("first_tts_ttfa_ms"),
                }
                for t in session.metrics["turns"]
            ]
            return {
                "scenario": scenario["name"],
                "condition": condition,
                "turns_observed": len(turn_metrics),
                "turn_metrics": turn_metrics,
                "booked": len(booked),
                "expected": scenario["expected_appointments"],
                "passed": len(booked) == scenario["expected_appointments"],
            }
        finally:
            await store.close()


def summarize_latencies(results: list[dict]) -> dict:
    """Compute mean, p50, and p95 across all observed live turns."""
    summary = {}
    for key in ("first_audio_ms", "llm_ttft_ms", "tts_ttfa_ms"):
        vals = sorted(
            float(m[key]) for r in results for m in r.get("turn_metrics", []) if m.get(key) is not None
        )
        if not vals:
            continue
        p95_idx = min(len(vals) - 1, int(0.95 * (len(vals) - 1)))
        summary[key] = {
            "n": len(vals),
            "mean_ms": round(statistics.mean(vals), 2),
            "p50_ms": round(statistics.median(vals), 2),
            "p95_ms": round(vals[p95_idx], 2),
        }
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Actually invoke paid STT/LLM/TTS providers.")
    parser.add_argument("--asr-condition", default="clean", choices=["clean", *CONDITIONS, "all"])
    parser.add_argument("--runs", type=int, default=1, help="Number of full scenario sweeps to execute.")
    parser.add_argument("--pause-seconds", type=float, default=20.0, help="Pause between live scenarios for rate limits.")
    parser.add_argument("--out", type=Path, help="Optional JSON output path for the research artifact.")
    args = parser.parse_args(argv)

    conditions = list(CONDITIONS) if args.asr_condition == "all" else [args.asr_condition]
    total_turns = sum(len(s["turns"]) for s in SCENARIOS) * len(conditions) * max(1, args.runs)
    if not args.execute:
        print("DRY RUN — no paid provider or carrier calls made.")
        print(f"Scenarios: {[s['name'] for s in SCENARIOS]} x {args.runs} run(s)")
        print(f"ASR conditions: {conditions}")
        print(f"Estimated paid provider calls: ~{total_turns} STT/TTS turns + ~{total_turns * 2} Groq turns")
        print("Pass --execute after owner spend approval to run live.")
        return 0

    settings = Settings()
    missing = settings.missing_voice_settings()
    if missing:
        print(f"Cannot execute: missing voice settings: {missing}", file=sys.stderr)
        return 2

    results = []
    call_index = 0
    for run_num in range(1, max(1, args.runs) + 1):
        for cond in conditions:
            for scenario in SCENARIOS:
                if call_index > 0 and args.pause_seconds > 0:
                    time.sleep(args.pause_seconds)
                call_index += 1
                row = asyncio.run(run_scenario(scenario, cond, settings))
                row["run"] = run_num
                results.append(row)
    payload = {
        "evidence_class": "live_provider_loopback_synthetic_caller",
        "runs": args.runs,
        "latency_summary": summarize_latencies(results),
        "results": results,
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
