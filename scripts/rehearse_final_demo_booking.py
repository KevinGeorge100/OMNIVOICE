"""Live-provider, synthetic Vobiz media rehearsal for the marked final demo.

This uses a temporary SQLite fixture and local synthetic caller audio. It never
connects to Vobiz, places a PSTN call, or writes to the configured demo DB.
Only allowlisted booleans and counts are printed; transcripts stay in memory.
"""

import asyncio
import base64
import json
import logging
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from omnivoice.actions import ActionEngine  # noqa: E402
from omnivoice.audio import mulaw_encode  # noqa: E402
from omnivoice.config import Settings  # noqa: E402
from omnivoice.demo_fixture import prepare_demo  # noqa: E402
from omnivoice.providers import Groq  # noqa: E402
from omnivoice.rag import Knowledge  # noqa: E402
from omnivoice.sales import SalesService, register_sales_tools  # noqa: E402
from omnivoice.session import CallSession  # noqa: E402
from omnivoice.store import Store  # noqa: E402
from omnivoice.tools import ToolRegistry  # noqa: E402
from omnivoice.transport import MediaTransport  # noqa: E402
from omnivoice.vad import SileroFactory  # noqa: E402
from scripts.rehearse_live_voice_sales_agent import synthesize_caller, wait_for_live  # noqa: E402
from scripts.rehearse_voice_sales_agent import TimedEvents  # noqa: E402


class SyntheticVobizSocket:
    def __init__(self):
        self.incoming = asyncio.Queue()
        self.sent = []
        self.auto_mark = True
        self.closed = False

    async def receive_json(self):
        return await self.incoming.get()

    async def send_json(self, packet):
        self.sent.append(packet)
        if packet.get("event") == "checkpoint" and self.auto_mark:
            await self.incoming.put({"event": "playedStream", "name": packet["name"]})

    async def close(self, code=1000):
        self.closed = True
        await self.incoming.put({"event": "stop"})


async def spoken_turn(carrier, session, task, phrase):
    """Feed real synthetic PCM speech through the Vobiz PCMU boundary."""
    before = len(session.metrics["turns"])
    audio = await asyncio.wait_for(asyncio.to_thread(synthesize_caller, phrase), 35)
    for offset in range(0, len(audio), 320):
        frame = audio[offset:offset + 320].ljust(320, b"\0")
        await carrier.incoming.put({
            "event": "media", "streamId": "synthetic-vobiz-stream",
            "media": {"track": "inbound", "payload": base64.b64encode(mulaw_encode(frame)).decode()},
        })
        await asyncio.sleep(0.02)
    for _ in range(10):
        await carrier.incoming.put({
            "event": "media", "streamId": "synthetic-vobiz-stream",
            "media": {"track": "inbound", "payload": base64.b64encode(b"\xff" * 160).decode()},
        })
        await asyncio.sleep(0.02)
    await wait_for_live(lambda: len(session.metrics["turns"]) > before, task, carrier, 40)
    await wait_for_live(lambda: session.response is None or session.response.done(), task, carrier, 40)
    return session.metrics["turns"][-1]


async def run():
    settings = Settings()
    if ((settings.stt_provider, settings.tts_provider) != ("gnani", "gnani")
            or not settings.gnani_api_key.get_secret_value()
            or not settings.groq_api_key.get_secret_value()
            or not settings.silero_model.is_file()):
        return {"status": "BLOCKED_BY_CONFIGURATION"}
    verdict = {"status": "FAIL", "level": "live_provider_synthetic_non_pstn"}
    with tempfile.TemporaryDirectory() as folder:
        db_path = Path(folder) / "fixture.db"
        tenant_id = prepare_demo(db_path)["tenant_id"]
        store = Store(db_path)
        await store.open()
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as http:
            carrier = SyntheticVobizSocket()
            actions = ActionEngine(store, http)
            events = TimedEvents()
            registry = ToolRegistry(store, actions, events=events)
            register_sales_tools(registry, SalesService(store))
            services = SimpleNamespace(
                settings=settings, http=http, actions=actions, tool_registry=registry,
                events=events,
                knowledge=Knowledge(store), llm=Groq(settings, http),
                vad=SileroFactory(settings.silero_model),
            )
            session = CallSession(
                "synthetic-final-demo", await store.tenant(tenant_id),
                MediaTransport(carrier, "vobiz", "synthetic-vobiz-stream"), services,
            )
            task = asyncio.create_task(session.run())
            try:
                await wait_for_live(
                    lambda: any(p.get("event") == "checkpoint" for p in carrier.sent),
                    task, carrier, 50,
                )
                await wait_for_live(lambda: not session.fsm.playing, task, carrier, 10)

                qa = await spoken_turn(carrier, session, task, "How does your voice pipeline work?")
                await wait_for_live(lambda: not session.fsm.playing, task, carrier, 10)
                before_availability_events = len(events.tool_events)
                availability = await spoken_turn(
                    carrier, session, task, "Check available demo slots."
                )
                await wait_for_live(lambda: not session.fsm.playing, task, carrier, 10)
                offers = session.sales_state.get("offered_slot_details", [])
                four = [row for row in offers if row["start_at"][11:16] == "16:00"]
                verdict["generic_tool_invoked"] = (
                    availability.get("path") == "demo_sales_tool"
                    and any(event["event"] == "tool.requested"
                            and event["tool"] == "check_demo_slots"
                            for event in events.tool_events[before_availability_events:])
                )
                verdict["actual_slots_spoken"] = (
                    len(offers) == 3 and len(four) == 1
                    and "4 PM" in availability.get("agent_response", "")
                    and "5 PM" in availability.get("agent_response", "")
                )
                carrier.auto_mark = False
                before_booking_events = len(events.tool_events)
                proposal = await spoken_turn(carrier, session, task, "Book the four PM slot.")
                pending = await store.one(
                    "SELECT status,arguments FROM actions WHERE tenant_id=? AND call_id=?",
                    (tenant_id, session.id),
                )
                verdict["selection_matches_offered_slot"] = bool(
                    pending and len(four) == 1
                    and json.loads(pending["arguments"])["slot_id"] == four[0]["id"]
                )
                verdict["staged_before_confirmation"] = bool(
                    pending and pending["status"] == "staged"
                    and proposal.get("path") == "demo_sales_tool"
                    and "Should I book" in proposal.get("agent_response", "")
                    and any(event["event"] == "tool.requested"
                            and event["tool"] == "schedule_demo"
                            for event in events.tool_events[before_booking_events:])
                )
                verdict["booking_count_before_confirmation"] = len(await store.rows(
                    "SELECT id FROM demo_bookings WHERE tenant_id=?", (tenant_id,),
                ))
                marks = [p["name"] for p in carrier.sent if p.get("event") == "checkpoint"]
                if not marks:
                    raise RuntimeError("No playback acknowledgement to arm booking")
                await carrier.incoming.put({"event": "playedStream", "name": marks[-1]})
                await wait_for_live(lambda: not session.fsm.playing, task, carrier, 10)
                armed = await store.one(
                    "SELECT status FROM actions WHERE tenant_id=? AND call_id=?",
                    (tenant_id, session.id),
                )
                verdict["armed_after_playback"] = bool(armed and armed["status"] == "armed")
                carrier.auto_mark = True
                confirmation = await spoken_turn(carrier, session, task, "Yes.")
                await wait_for_live(lambda: not session.fsm.playing, task, carrier, 10)
                bookings = await store.rows(
                    "SELECT id,slot_id FROM demo_bookings WHERE tenant_id=?", (tenant_id,),
                )
                verdict["booking_count_after_confirmation"] = len(bookings)
                verdict["committed_once"] = (
                    len(bookings) == 1 and session.metrics["tool_summary"]["committed"] == 1
                )
                verdict["spoken_success_grounded"] = (
                    confirmation.get("path") == "confirmation"
                    and confirmation.get("agent_response") == "Done. Your demo is booked."
                    and confirmation.get("outbound_audio_bytes", 0) > 0
                    and len(bookings) == 1
                )
                verdict["qa_llm_live"] = (
                    qa.get("path") in {"foreground_rag", "llm_tool"}
                    and qa.get("llm_ttft_ms") is not None
                    and qa.get("outbound_audio_bytes", 0) > 0
                )
                verdict["gnani_stt_and_tts_live"] = all(
                    turn.get("user_transcript", "").strip()
                    and turn.get("outbound_audio_bytes", 0) > 0
                    for turn in (qa, availability, proposal, confirmation)
                )
                verdict["vobiz_pcmu_frames"] = any(
                    p.get("event") == "playAudio"
                    and p.get("media", {}).get("contentType") == "audio/x-mulaw"
                    for p in carrier.sent
                )
                verdict["status"] = "PASS" if all([
                    verdict["generic_tool_invoked"], verdict["actual_slots_spoken"],
                    verdict["selection_matches_offered_slot"],
                    verdict["staged_before_confirmation"],
                    verdict["booking_count_before_confirmation"] == 0,
                    verdict["armed_after_playback"], verdict["committed_once"],
                    verdict["spoken_success_grounded"], verdict["qa_llm_live"],
                    verdict["gnani_stt_and_tts_live"], verdict["vobiz_pcmu_frames"],
                ]) else "FAIL"
            except Exception as error:
                verdict["failure_type"] = type(error).__name__
            finally:
                await carrier.incoming.put({"event": "stop"})
                try:
                    await asyncio.wait_for(task, 10)
                except Exception:
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
        await store.close()
    return verdict


if __name__ == "__main__":
    logging.getLogger("omnivoice.media").setLevel(logging.ERROR)
    result = asyncio.run(run())
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)
