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
import subprocess
import sys
import tempfile
import wave
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from omnivoice.actions import ActionEngine  # noqa: E402
from omnivoice.appointments import AppointmentService, register_appointment_tools  # noqa: E402
from omnivoice.audio_degrade import CONDITIONS, degrade  # noqa: E402
from omnivoice.config import Settings  # noqa: E402
from omnivoice.providers import (  # noqa: E402
    GnaniSTT,
    GnaniTTS,
    Groq,
    SarvamSTT,
    SarvamTTS,
    select_speech_provider,
)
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
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Text", text, "-OutFile", str(out_path)],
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
    """Stream 8kHz PCM in 20ms frames followed by 1.2s silence so VAD closes the turn."""
    for offset in range(0, len(pcm), 320):
        chunk = pcm[offset:offset + 320]
        if len(chunk) < 320:
            chunk = chunk.ljust(320, b"\x00")
        await socket.inbound.put(json.dumps({
            "event": "media",
            "media": {"payload": base64.b64encode(chunk).decode("ascii")},
        }))
        await asyncio.sleep(0.02)
    silence = base64.b64encode(b"\x00" * 320).decode("ascii")
    for _ in range(60):
        await socket.inbound.put(json.dumps({"event": "media", "media": {"payload": silence}}))
        await asyncio.sleep(0.02)


async def run_scenario(scenario: dict, condition: str, settings: Settings) -> dict:
    """Run one unscripted live-provider clinic scenario in an isolated temp DB."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp_dir = Path(tmp)
        store = Store(tmp_dir / "clinic_rehearsal.db")
        await store.open()
        try:
            tenant = await store.create_tenant({
                "name": "Sunrise Clinic",
                "greeting": "Welcome to Sunrise Clinic. How may I help you today?",
                "vertical": "clinic",
                "confirmation_phrases": ["yes confirm booking"],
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

            rag = Knowledge(store)
            actions = ActionEngine(store, None)
            tools = ToolRegistry(store, actions)
            register_appointment_tools(tools, appts)

            vad = SileroFactory(settings.silero_model)
            stt_factory = select_speech_provider(
                settings.stt_provider, "stt", lambda: SarvamSTT(settings), lambda: GnaniSTT(settings),
            )
            tts_factory = select_speech_provider(
                settings.tts_provider, "tts", lambda: SarvamTTS(settings), lambda: GnaniTTS(settings),
            )
            llm = Groq(settings)
            events = TimedEvents()
            socket = CarrierSocket()
            transport = MediaTransport(socket, "exotel")
            session = CallSession(
                tenant=tenant,
                line={"id": "rehearsal-line", "provider": "exotel"},
                call_id=f"rehearsal-{scenario['name']}-{condition}",
                transport=transport,
                store=store,
                rag=rag,
                vad=vad,
                stt=stt_factory(),
                tts=tts_factory(),
                llm=llm,
                actions=actions,
                tools=tools,
                settings=settings,
                events=events,
                caller_id="cid:rehearsal",
            )
            task = asyncio.create_task(session.run())
            await socket.inbound.put(json.dumps({"event": "start", "start": {"callSid": session.call_id, "streamSid": "s1"}}))
            await until(lambda: any(e["type"] == "call.started" for e in events.items), timeout=15)

            for idx, utterance in enumerate(scenario["turns"]):
                wav = synthesize_sapi_wav(utterance, tmp_dir / f"turn_{idx}.wav")
                if condition != "clean":
                    wav = degrade(wav, condition, seed=idx)
                await send_caller_turn(socket, wav_to_pcm(wav))
                await asyncio.sleep(2.5)

            await socket.inbound.put(json.dumps({"event": "stop"}))
            await asyncio.wait_for(task, timeout=20)
            booked = await store.rows("SELECT id FROM appointments WHERE tenant_id=?", (tenant["id"],))
            return {
                "scenario": scenario["name"],
                "condition": condition,
                "booked": len(booked),
                "expected": scenario["expected_appointments"],
                "passed": len(booked) == scenario["expected_appointments"],
            }
        finally:
            await store.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Actually invoke paid STT/LLM/TTS providers.")
    parser.add_argument("--asr-condition", default="clean", choices=["clean", *CONDITIONS, "all"])
    args = parser.parse_args(argv)

    conditions = list(CONDITIONS) if args.asr_condition == "all" else [args.asr_condition]
    total_turns = sum(len(s["turns"]) for s in SCENARIOS) * len(conditions)
    if not args.execute:
        print("DRY RUN — no paid provider or carrier calls made.")
        print(f"Scenarios: {[s['name'] for s in SCENARIOS]}")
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
    for cond in conditions:
        for scenario in SCENARIOS:
            results.append(asyncio.run(run_scenario(scenario, cond, settings)))
    print(json.dumps({"evidence_class": "live_provider_loopback_synthetic_caller", "results": results}, indent=2))
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
