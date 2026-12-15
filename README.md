<div align="center">

<img src="docs/assets/banner.svg" alt="OmniVoice: voice agents built for the phone line" width="100%">

<br>

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-WebSockets-059669?style=flat-square&logo=fastapi&logoColor=white)
![Carriers](https://img.shields.io/badge/Carriers-Exotel%20%C2%B7%20Twilio-0ea5e9?style=flat-square)
![Speech](https://img.shields.io/badge/Speech-Sarvam%20%C2%B7%20Gnani-8b5cf6?style=flat-square)
![Status](https://img.shields.io/badge/Status-engineering%20MVP-f59e0b?style=flat-square)

**[Product site](https://omnivoice-self.vercel.app/)** · **[Quick start](#quick-start)** · **[Architecture](#architecture)** · **[Evidence](#performance-and-evaluation)** · **[Developer guide](docs/DEVELOPER_GUIDE.md)**

</div>

OmniVoice is a telephony-first FastAPI media engine for streaming speech, grounded knowledge, and confirmation-gated enterprise actions. Historical Exotel handset calls verified its basic voice path; the latest sales-action workflow is validated in local carrier loopback. It is a telephony platform with an operations console, not a browser chatbot.

<p align="center">
  <img src="docs/assets/call-pipeline.svg" alt="Call pipeline: caller, carrier, listen, think, speak, with barge-in cancellation and confirmation-gated writes" width="100%">
</p>

> [!IMPORTANT]
> **Engineering status, not a production SLA.** Live Exotel handset calls have validated the basic PSTN conversation path. The published 56-turn latency study used a live gateway harness with real Groq and Sarvam providers and a synthetic STT endpoint offset; it was **not** a physical PSTN mouth-to-ear test. Sub-500 ms voice turnaround and sub-50 ms interruption remain product targets. See [current status](docs/PROJECT_STATUS.md) and the [benchmark method](docs/OV006_BENCHMARK_RESULTS.md).

## Why OmniVoice?

A phone conversation cannot wait for a chain of blocking transcription, retrieval, inference, and synthesis requests. It also cannot ignore a caller who interrupts. OmniVoice keeps carrier audio, neural voice detection, speech recognition, retrieval, model generation, and speech output in overlapping asynchronous streams.

| Conventional voice wrapper | OmniVoice's implemented path |
| --- | --- |
| Wait for a complete request before starting each stage | Stream STT, LLM text, and TTS audio across bounded async tasks |
| Query remote knowledge for every answer | Check approved FAQ answers and an optional bounded in-memory semantic cache first; retrieve context on misses |
| Treat noise or every short utterance as a barge-in | Combine per-call Silero VAD with transcript-based backchannel filtering and carrier playback clear |
| Execute a model-proposed business write immediately | Stage registered writes and require playback acknowledgment plus an explicit final-turn confirmation |

## Product preview

For a repeatable presentation, use the [final demo runbook](docs/FINAL_DEMO_RUNBOOK.md). It keeps synthetic loopback, historical Exotel PSTN and future carrier validation clearly separated.

The [product site](https://omnivoice-self.vercel.app/) presents the system and an illustrative browser audio experience. The actual caller path is **PSTN/SIP → carrier media WebSocket → OmniVoice**. The embedded [operations console](omnivoice/static/) manages tenants, knowledge, lines, calls, and action activity. The diagrams in this README are architectural illustrations; the console screenshots below are real captures.

### Operations console

<p align="center">
  <img src="docs/assets/console/overview.png" alt="Operations console overview: recorded P95 latency, knowledge entries, call activity and recent calls" width="100%">
</p>

<table>
  <tr>
    <td width="50%"><img src="docs/assets/console/call-history.png" alt="Call history with carrier, status and server first-audio timing"><br><sub><b>Call history</b> · searchable sessions with outcome and timing</sub></td>
    <td width="50%"><img src="docs/assets/console/call-inspector.png" alt="Call inspector showing turns, metrics and actions"><br><sub><b>Call inspector</b> · per-turn conversation, metrics and actions</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/assets/console/analytics.png" alt="Analytics: total calls, durations, interrupted turns, carrier mix and outcomes"><br><sub><b>Analytics</b> · aggregates calculated from persisted tenant calls</sub></td>
  </tr>
</table>

> [!NOTE]
> Captures from a local development tenant (**OmniVoice Test**) with session IDs, lines and transcript text redacted. Figures such as the 1332 ms P95 are recorded local turns that exclude carrier transit and acoustic playback; they are **not** the live-gateway benchmark below, and not a production or PSTN latency claim.

<details>
<summary>Explore the call lifecycle</summary>

1. A caller reaches an Exotel or Twilio number connected to OmniVoice.
2. Carrier audio is decoded and fanned out to STT and per-call neural VAD.
3. The session checks for an armed action confirmation, then approved fast answers, then contextual retrieval and streamed inference.
4. Speech segments stream to TTS and are framed for the carrier while the caller can still speak.
5. An accepted interruption cancels the current response and sends a carrier `clear` event; a write never commits from partial speech.

</details>

## Core capabilities

| Area | Implemented today |
| --- | --- |
| **Full-duplex call loop** | Concurrent receive, STT, VAD, response, and playback tasks with bounded queues and a Speak / Listen / Idle state machine. |
| **Barge-in** | Neural speech detection, transcript-based backchannel suppression, response cancellation, and carrier buffer clear. Acoustic stop-at-handset timing remains unmeasured. |
| **Indian-language speech pipeline** | Sarvam streaming STT/TTS and configurable language codes. End-to-end multilingual telephone verification is still planned. |
| **Carrier adapters** | Exotel PCM16 AgentStream path and Twilio G.711 μ-law path. Live handset validation exists for Exotel; Twilio PSTN validation remains open. |
| **Grounded answers** | Exact approved FAQs, optional local semantic embeddings/FAISS cache, foreground retrieval, and Groq token streaming. Background prediction warms likely FAQ topics. |
| **Enterprise actions** | Tenant-registered read/write tools, speculative read calls, staged writes, playback-mark arming, explicit verbal confirmation, and idempotency-key dispatch. |
| **Isolation and observation** | Tenant-scoped API tokens and data access, SQLite WAL, call metrics, a call inspector, benchmark export, and evaluation tooling. |

The [architecture reference](docs/ARCHITECTURE.md) covers codecs, queue ownership, cancellation, cache coherence, and action state transitions.

## Architecture

```mermaid
flowchart TB
    Caller["PSTN caller"] --> Carrier["Exotel PCM16 / Twilio μ-law"]
    Carrier --> Transport["FastAPI carrier WebSocket + transport adapter"]
    Transport --> Admission["Capacity admission + bounded buffering"]
    Admission --> Audio["Decode + causal 8→16 kHz audio"]
    Audio --> VAD["Silero VAD · per-call state"]
    Audio --> STT["Sarvam default / Gnani optional STT"]
    VAD --> FSM["Speak / Listen / Idle · interruption"]
    STT --> FSM
    FSM --> Session["CallSession orchestration"]
    Session --> Fast["Approved FAQ + speculative cache"]
    Fast -->|miss| RAG["Tenant-scoped retrieval · FAISS when enabled"]
    RAG --> LLM["Groq streaming inference"]
    Fast -->|hit| TTS["SpeechSegmenter + Sarvam/Gnani TTS"]
    LLM --> TTS
    TTS --> Frames["Carrier framing + playback marks"]
    Frames --> Carrier
    Session --> Tools["Registered read tools / confirmation-gated writes"]
    Session --> Store["SQLite tenant data + call telemetry"]
    Store -.-> Research["Optional bounded Langfuse research export"]
    FSM -.->|cancel + clear| Transport
```

### A turn can be interrupted

```mermaid
sequenceDiagram
    participant Caller
    participant Carrier as Exotel / Twilio
    participant Engine as VAD + CallSession
    participant STT as Sarvam / Gnani STT
    participant Think as Cache / RAG / Groq
    participant TTS as Sarvam / Gnani TTS
    Caller->>Carrier: Speech on PSTN
    Carrier->>Engine: Streaming audio frames
    par Concurrent listening
        Engine->>STT: Forward decoded audio
        Engine->>Engine: VAD probabilities
    end
    STT-->>Engine: Partial / final transcript
    Engine->>Think: Fast answer or grounded generation
    Think-->>Engine: Answer / streamed speech segments
    Engine->>TTS: Stream text
    TTS-->>Engine: PCM audio
    Engine->>Carrier: Framed audio + playback mark
    Carrier-->>Caller: Speech playback
    Caller->>Carrier: Interrupts while agent speaks
    Carrier->>Engine: New speech frames
    Engine->>Engine: VAD candidate + transcript decision
    Engine->>TTS: Cancel active generation
    Engine->>Carrier: Clear queued playback
    Engine->>STT: Continue listening for next turn
```

The diagrams show control flow, not measured network timing. Exotel and Twilio use different carrier codecs and frame sizes; [transport details](docs/DEVELOPER_GUIDE.md#media-and-duplex-invariants) distinguish them.

## Tech stack

| Layer | Technology |
| --- | --- |
| Media/API | Python 3.11, FastAPI, asyncio, Uvicorn, WebSockets |
| Speech and turn-taking | Sarvam STT/TTS default, Gnani Prisma/Timbre optional, Silero ONNX VAD, FlexDuo state machine |
| Reasoning and knowledge | Groq streaming inference, local FAISS, optional FastEmbed multilingual embeddings |
| Data and operations | SQLite WAL, tenant-scoped console, Server-Sent Events, opt-in Langfuse research export |
| Product site | Next.js 16, React 19, Tailwind CSS 4; deployed separately from the voice backend |

## Quick start

On Windows with Python 3.11, install the local Silero model once before starting the service:

```powershell
git clone https://github.com/KevinGeorge100/OMNIVOICE.git
cd OMNIVOICE
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements.lock -e '.[dev,semantic]'
.\.venv\Scripts\python.exe -m omnivoice.cli models
.\start.ps1
```

The startup script initializes local configuration and serves the API/console at [http://127.0.0.1:8000](http://127.0.0.1:8000); on later runs it can also recreate a missing virtual environment. It does **not** download models, provision carrier numbers, or supply provider credentials. Read the locally generated `.env` to use `OMNI_ADMIN_TOKEN`; never commit or share it.

<details>
<summary>Manual setup and optional semantic models</summary>

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements.lock -e '.[dev,semantic]'
.\.venv\Scripts\python.exe -m omnivoice.cli init
.\.venv\Scripts\python.exe -m omnivoice.cli models --semantic
```

Set `OMNI_SEMANTIC_ENABLED=true` only after installing the embedding model. Without it, approved exact FAQs and lexical document retrieval remain available. Model downloads occur during setup, not application startup.

</details>

## Real telephony setup

| Stage | What you configure |
| --- | --- |
| **Local development** | `OMNI_SARVAM_API_KEY`, `OMNI_GROQ_API_KEY`, local Silero model, enterprise, approved knowledge, and greeting. The browser console is administrative; localhost is not publicly reachable by a carrier. |
| **Exotel** | An existing Exophone with AgentStream enabled, a public HTTPS/WSS origin in `OMNI_PUBLIC_BASE_URL`, and the private stream URL returned by **Connection details** in the Exotel VoiceBot flow. |
| **Twilio** | A configured line, the signed `/telephony/twilio/{line_id}` webhook from **Connection details**, `OMNI_TWILIO_AUTH_TOKEN`, and the resulting bidirectional Media Stream. Live PSTN verification is still pending. |
| **Deployment** | A persistent single-worker backend, durable SQLite volume, TLS/WSS, WebSocket upgrades, secret management, and carrier-specific validation before customer use. |

[Step-by-step setup](docs/DEVELOPER_GUIDE.md#first-live-phone-call) · [Deployment guide](docs/DEPLOYMENT.md)

## Performance and evaluation

<p align="center">
  <img src="docs/assets/evidence-classes.svg" alt="Five evidence classes, from real PSTN to scripted simulation, kept separate" width="100%">
</p>

| Evidence class | Current statement |
| --- | --- |
| **Target** | Sub-500 ms voice turnaround and sub-50 ms interruption are design goals, not service guarantees. |
| **Measured — live gateway harness** | 56 valid turns across 6 sessions; median server transcript-to-first-outbound-audio was **774.76 ms** overall and **261.12 ms** for the fast-cache subset. Groq and Sarvam calls were live; the STT endpoint used a 120 ms synthetic harness offset. [Method and distributions](docs/OV006_BENCHMARK_RESULTS.md). |
| **Verified separately — PSTN path** | Historical Exotel handset calls demonstrated inbound conversation and barge-in. They did not establish a mouth-to-ear latency distribution. [Validation status](docs/PROJECT_STATUS.md). |
| **Research — agent routing** | OV-030: 60/76 exact synthetic case routing on the full live Groq first-proposal pass; seven provider failures retained. [Definitions](docs/research/FINAL_METRICS_REGISTRY.md). |
| **Research — voice sales** | OV-031: 12/12 deterministic local-loopback scenarios; seven retained live Gnani/Groq/Gnani loopback attempts, five failures and two passes. No physical agentic PSTN call. [Rehearsal report](docs/research/OV-031_VOICE_AGENT_REHEARSAL.md). |
| **Not yet validated** | Physical acoustic mouth-to-ear latency, latest agentic PSTN workflow, carrier transit, Twilio PSTN behavior, and a multilingual/noise corpus baseline. |

The server records STT endpoint **proxy**, fast lookup, RAG retrieval, LLM TTFT, speech buffer delay, TTS first audio, carrier framing/send, and first outbound audio timings. Missing stages remain unavailable rather than zero. [Metric definitions and exclusions](docs/LATENCY_EVALUATION.md) · [Corpus/replay contract](docs/EVALUATION.md).

## Security & action safety

Enterprise API tokens are hashed at rest and scoped to a tenant. Registered tool endpoints require public HTTPS addresses; DNS is checked and pinned, redirects are disabled, and the model cannot choose an arbitrary URL or execute uploaded SQL. Speculative tools are read-only. Write proposals are staged, bound to a call and tenant, armed after a playback mark, and committed only after an exact final-turn confirmation; an idempotency key accompanies dispatch. An ambiguous downstream write outcome requires reconciliation rather than an automatic retry. [Action details](docs/DEVELOPER_GUIDE.md#enterprise-action-contract).

This is an MVP security architecture, not a compliance certification. A current known issue is the Exotel stream token in the WSS path, which can appear in proxy logs; see [project status](docs/PROJECT_STATUS.md).

## Repository map

| Path | Purpose |
| --- | --- |
| [`omnivoice/`](omnivoice/) | FastAPI endpoints, media session, providers, VAD, retrieval, actions, storage, and latency telemetry |
| [`omnivoice/static/`](omnivoice/static/) | Embedded operations console |
| [`landing/`](landing/) | Separate customer-facing Next.js product site |
| [`docs/`](docs/) | Architecture, PRD, deployment, evaluation, status, backlog, and ADRs |
| [`tests/`](tests/) | API, dialogue, streaming, tenant, voice continuity, latency, and browser checks |
| [`scripts/`](scripts/) | Release gate, live-gateway benchmark, metric export, and summaries |
| [`.agents/`](.agents/) | Repository development rules and validation skills |

## Status & roadmap

**Implemented:** single-worker telephony MVP, historical Exotel handset validation, Twilio adapter, full-duplex cancellation, tenant knowledge, provider recovery/capacity controls, confirmation-gated local sales tools, operations console, and server-side research instrumentation. **Research package:** OV-033 consolidates the [evidence index](docs/research/FINAL_EVIDENCE_INDEX.md) and [local demo](docs/FINAL_DEMO_SCRIPT.md). **Deferred:** OV-032 Railway deployment, physical validation of the latest sales path, acoustic PSTN latency, distributed persistence, external CRM/calendar, and full multilingual evaluation. The [backlog](docs/BACKLOG.md) and [roadmap](docs/ROADMAP.md) track scope.

## Documentation

| Start here | Go deeper |
| --- | --- |
| [Developer guide](docs/DEVELOPER_GUIDE.md) · [Current project status](docs/PROJECT_STATUS.md) | [Architecture](docs/ARCHITECTURE.md) · [PRD](docs/PRD.md) · [ADR index](docs/adr/README.md) |
| [Deployment](docs/DEPLOYMENT.md) · [Backlog](docs/BACKLOG.md) | [Latency protocol](docs/LATENCY_EVALUATION.md) · [Benchmark results](docs/OV006_BENCHMARK_RESULTS.md) · [Evaluation contract](docs/EVALUATION.md) |
| [Contributing](CONTRIBUTING.md) · [Definition of done](docs/DEFINITION_OF_DONE.md) | [Roadmap](docs/ROADMAP.md) |

---

**OmniVoice** · Real-time voice infrastructure for the telephone network. Built to be measured, interrupted, and improved.
