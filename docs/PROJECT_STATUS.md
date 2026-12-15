# OmniVoice — Project Status

**Current Maturity Level:** **MINIMUM VIABLE PRODUCT (MVP) — historical Exotel PSTN path and one current Vobiz PSTN voice call verified; sales actions remain locally validated**
**Document Status:** Living reality baseline
**Last Updated:** 2026-12-15 (synced through OV-093: clinic features, client onboarding, staff management, research updates, and deployment plan)
**Historical OV-033 branch-creation base:** `3e37f66c542917c346d3f86cc9eeb37920c6e146` (OV-033 subsequently merged)

---

## 1. Executive Summary & Reality Statement

> **Client onboarding & staff management (2026-12-15, OV-087 to OV-091, OV-093):** One-time invite links (`POST /api/tenants/{id}/invites`, additive `invites` table) let a client owner join without the platform administrator token; `client-owner` is confined to its own client (FAQs, knowledge, staff invites, and staff list/removal via `GET`/`DELETE /api/tenants/{id}/staff`). The console includes a role- and order-gated clinic setup checklist wizard (`OV-089`), client-facing sign-in with the token path behind `"Platform admin? Connect with a token"` (`OV-090`), and a guided 3-step first-run setup with `POST /api/auth/setup/check` (`OV-091`). Forced password change on first login is not built (requires schema approval).

> **Clinic appointment tools, caller-ID & R2/R3 research (2026-12-13 to 2026-12-15, OV-078 to OV-086):** Clinic tenants (`vertical: clinic`) have doctor/slot lookup, book, cancel, reschedule and callback tools (all confirmation-gated with doctor/date/time read-back), a fixed emergency keyword redirect naming 112 (not triage), console clinic desk (`OV-080`), and keyed non-reversible `cid:` caller-ID resolution (`OV-081`, tested end-to-end with scripted LLM/speech over real Vobiz webhook + media WebSocket). Research updates (`OV-082`..`OV-086`) added a 42-case clinic fault matrix + 15 hostile-proposal cases (0 write-safety violations) and a simulated H-clinic content-bearing confirmation study in Paper 1 (not yet submitted). Evidence is synthetic/scripted only; no real clinic, patient, HIS integration, human call transfer, or Malayalam/Hindi validation exists.

> **Deployment plan (2026-12-15, OV-039):** `docs/DEPLOYMENT_PLAN.md` defines steps `D0`–`D8` for permanent cloud hosting. **Nothing is deployed**; `D0` owner decisions (provider/region, monthly budget + cap, custom domain, admin token custody) and spend approval are still pending.

> **Console live-call fallback (2026-12-13, OV-075):** The console's live-call panel polls `calls?status=active` every 5 s when the event stream delivers nothing within 6 s, and labels the status as polling. Reason: in a test on 2026-12-13 a Cloudflare quick tunnel returned HTTP 200 for the stream but delivered no bytes (45 s, two attempts), while the same stream worked directly on localhost. Verified with a stalled-stream browser test plus a healthy-stream control (`tests/browser_live_fallback.py`, in gate 4) on synthetic data; **not re-tested through a real tunnel after the change**. The tunnel test used a scratch database, no provider and no carrier.

> **Research evaluation (2026-12-13, OV-063 to OV-074):** Confirmation policies P1-P4 behind one interface (`omnivoice/confirmation.py`); pre-registered Experiment A with a simulated stage 1 (synthetic text faults, not real speech), a recording kit, telephone-degradation tooling, a guarded speech-to-text runner and analysis code (tested on fixtures; **no recorded data exist yet**); layer attribution from payload-free telemetry and a 56-case fault-injection matrix with write-safety invariants (`data/research/fault_matrix.json`, synthetic, scripted providers: 18/25 layers named correctly with rules fixed in advance, 21/25 with post-hoc revised rules, 0 write-safety violations); a pass^k reliability estimator. Paper 1 (6 pages, IEEE format, 16 verified references) is prepared, **not submitted**. See `docs/research/CONTRIBUTIONS.md`. 543 automated tests pass; release gate 6/6.

> **First current-build Vobiz PSTN voice call (2026-10-26):** One controlled real inbound call reached the latest OmniVoice build through Vobiz. The operator heard a greeting and an answer to an OmniVoice overview question; local telemetry recorded two turns, one barge-in event, zero errors, and zero business actions. The Vobiz CDR records an answered 39-billed-second call with normal caller hangup. A preceding failed media session exposed transient queue overflow, corrected in `361e528` with bounded backpressure and regression coverage. The operator reported some stuttering and an unnatural conversational tone; conversation tuning is separate work. [First-call evidence](research/VOBIZ_PSTN_VALIDATION_TEMPLATE.md). **Repeated-call reliability, PSTN latency performance, and business-action execution over PSTN remain to be validated.**

> **OV-033 evidence consolidation:** The core voice pipeline, Sarvam-default/Gnani-optional speech integrations, FlexDuo interruption, tenant-local FAQ/FAISS retrieval, natural dialogue, bounded provider recovery/capacity, tenant-scoped tools, confirmation-gated SQLite sales workflow, opt-in Langfuse research export and Operations Console are implemented. OV-030's 76-case synthetic live-model proposal evaluation and OV-031's local voice-sales rehearsal are complete. OV-031 retained **seven** real-provider loopback attempts (**five failures, two passes**) and no physical PSTN attempt. The historical OV-005 handset calls verify the earlier voice path, not the latest sales path. Railway OV-032 is checkpointed on its own branch and **deferred, not deployed**. See the [canonical metric registry](research/FINAL_METRICS_REGISTRY.md), [evidence index](research/FINAL_EVIDENCE_INDEX.md) and [demo checklist](FINAL_DEMO_CHECKLIST.md).

> **OV-011A local foundation (2026-10-16):** A tenant-scoped `ToolRegistry` exposed one SQLite-backed business-profile read, administrator-registered HTTPS tools, and an opt-in official-SDK MCP reference read to the Groq function-call loop. Read results return to the model for a bounded follow-up. Writes stage through `ActionEngine` and require playback arming and exact caller confirmation. At that milestone there was no sales/CRM/calendar connector, and it had not been exercised on a physical PSTN call.

> **OV-011B local sales workflow (2026-10-16):** Local tenant-scoped lead lookup, demo availability, booking and follow-up tools now use the existing `ToolRegistry` and `ActionEngine` confirmation boundary. SQLite conditional booking and a unique slot constraint prevent double booking. An offline scripted evaluation covers 25 labeled scenarios; it does not measure live Groq tool selection or PSTN performance. No external CRM/calendar connector or physical sales call has been verified.

> **OV-029 research observability (2026-10-16):** An opt-in Langfuse adapter adds synthetic case, tool, and confirmation observations to the offline sales evaluation and queues allowlisted numeric summaries after live calls. It is disabled by default, sends no transcript/audio/knowledge or caller/tenant identifiers, and does not wait on Langfuse during a call. Local fake-client tests verify the export shape and WebSocket teardown hook; a later synthetic remote smoke verified ingestion. No new physical PSTN call is claimed. OV-012 remains the planned PostgreSQL migration; OV-017 remains production OpenTelemetry tracing.

> **OV-030 research evaluation (2026-10-16):** A fixed 76-case synthetic dataset was run against the configured Groq model for tool proposal only (76 full-pass cases and 14 predetermined repeats). Full-pass routing accuracy was 78.95% including seven provider rate-limit failures; completed-response routing accuracy was 86.96%. Nine completed responses missed a required tool, mainly follow-up requests. The unchanged 25-case scripted action suite retained 25/25 expected outcomes, four confirmed commits, zero unsafe commits, and zero duplicate bookings. Eight additional scripted multi-step workflows passed, including one stale-slot recovery. These results measure neither agentic sales calls over physical PSTN nor mouth-to-ear latency; see [OV-030 research report](research/OV-030_AGENT_EVALUATION.md).

> [!IMPORTANT]
> **Real PSTN end-to-end telephone validation successfully completed (OV-005).**
> Live telephone validation was observed across 3 historical physical mobile telephone calls on an Exotel carrier line via secure WebSocket tunnel. Inbound carrier lifecycle, greeting dispatch (~250 ms), STT -> RAG -> LLM -> TTS -> PSTN audio loop, true acoustic barge-in, backchannel suppression, and full SQLite telemetry persistence were observed in that historical scope.
> Realtime turn-taking has been stabilized via ADR-001 (0 false interrupted turns, 0 false carrier clears, and 0 false barge-in events in Call #3; Call #2 turn-thrashing regression eliminated).
>
> **OV-023 & OV-024 Validation Status:**
> Voice continuity / natural TTS pipelining (OV-023) and graceful dialogue limitation handling (OV-024) are **COMPLETE** and verified via live bidirectional telephony gateway validation (`/ws/audio`). Real carrier/PSTN re-validation is deferred because Exotel trial credit is exhausted and additional credit requires commercial GST/KYC (this is an external carrier billing/KYC constraint for this academic/student project, not a software blocker). Historical OV-005 real PSTN evidence remains fully intact.

> **OV-028 / OV-009 / OV-010 update (2026-10-08):** Gnani Prisma STT and Timbre TTS are optional alongside the default Sarvam speech path; their latest healthy-path validation used provider/gateway flows, not a physical PSTN call. OV-009 adds bounded provider retries, cancellation-aware reconnects, no-replay protection after partial TTS/LLM output, and safe session fallbacks. OV-010 adds single-process call admission (`MAX_CALLS`, `TENANT_MAX_CALLS`), provider concurrency semaphores with 50 ms bounded wait, audio/VAD queue backlog ceilings (32 packets / 32,000 bytes) with code 1013 teardown, standard HTTP 429 `Retry-After` parsing, bounded-memory API throttling, and tenant-isolated capacity observability. All controls are validated deterministically locally; multi-worker and distributed Redis/PostgreSQL rate limiting remains future work.

OmniVoice is currently an **asynchronous, single-worker Python 3.11 voice application and media server**. It demonstrates a working integration between telephony WebSockets (Exotel/Vobiz; Twilio adapter unverified on PSTN) and AI cloud providers (Sarvam or Gnani for speech, Groq for LLM reasoning). It features a local neural VAD (Silero ONNX), an in-memory document vector index (FAISS), and an embedded administrative console.

---

## 2. Subsystem Status Matrix

### Working Subsystems (Validation level stated per item)
* **Real PSTN Inbound Telephony (`omnivoice/app.py`, `omnivoice/session.py`)**: Verified live over Exotel PSTN lines. Inbound audio ingress, causal transcoding, greeting synthesis (~250 ms), full-duplex session loop, and carrier hang-up handling validated across 3 physical mobile phone calls (OV-005).
* **Current Vobiz PSTN Voice Path (`omnivoice/app.py`, `omnivoice/session.py`)**: One controlled inbound PSTN call on 2026-10-26 confirmed audible greeting and one spoken answer, two recorded turns, and normal termination. This does not verify repeatability, a latency SLA, or PSTN business-action execution. [Evidence](research/VOBIZ_PSTN_VALIDATION_TEMPLATE.md).
* **Capacity & Overload Controls (`omnivoice/capacity.py`, `omnivoice/session.py`)**: Process-level admission, tenant concurrency caps, provider semaphores with 50 ms timeout, audio backpressure with 32 KB ceiling and code 1013 close, Retry-After backoff, and API sliding-window rate limiters (OV-010). A later Vobiz ingress fix allows up to 250 ms for transient queue drainage before the existing overload close.
* **Neural VAD (`omnivoice/vad.py`)**: Local Silero ONNX model running on CPU via ONNX Runtime. Evaluates 32 ms PCM frames with isolated recurrent state per call; the model-version label is not used as a cross-milestone performance claim.
* **Full-Duplex Interruption State Machine (`omnivoice/duplex.py`, `omnivoice/session.py`)**: `FlexDuo` acoustic candidate + transcript validation with backchannel suppression (e.g., *"yeah"*, *"mm hmm"*). Stabilized via ADR-001 with 750 ms bounded continuation coalescing and generation-stage control-intent suppression to prevent false interrupted turns and spurious carrier clears.
* **Carrier Barge-in Clear Dispatch (`omnivoice/transport.py`)**: Transmits `{"event": "clear"}` envelopes to carrier WebSockets to purge pending audio buffers upon true acoustic interruption of active playback.
* **Write Action Safety Gating (`omnivoice/actions.py`)**: Two-phase execution framework (`staged` $\rightarrow$ `armed` $\rightarrow$ `confirm` $\rightarrow$ `committed`). Requires exact match against tenant's configured confirmation phrases. Includes SSRF prevention against private IP addresses.
* **Audio Transcoding & Causal Upsampling (`omnivoice/audio.py`)**: G.711 $\mu$-law decode/encode and stateful 8 kHz to 16 kHz causal linear interpolation.
* **Customer Landing Website (`landing/`)**: Next.js 16 App Router website with Tailwind CSS v4, interactive Web Audio API acoustic synthesis demo, and ROI calculator. Marketing claims, code showcase, indicative pricing, and latency targets reconciled to match verified repository capabilities (OV-004). Premium enterprise visual design overhaul completed with editorial split hero, connected architectural pipeline, high-contrast dark developer console, structured ROI comparison, and light/mint/dark rhythmic sections (OV-022). Deployed live on Vercel at `https://omnivoice-self.vercel.app/`.

### Partial Subsystems
* **Exotel, Vobiz & Twilio Integration**: Inbound Exotel WebSocket media stream was verified on three historical PSTN calls (OV-005); the current Vobiz adapter completed one controlled inbound PSTN voice call. Outbound dialing exists (`/api/tenants/{id}/dial`), but Vobiz outbound and call progress analysis (answering machine detection, busy signals) remain unverified. Twilio live PSTN calls remain to be tested.
* **Regional Multilingual Speech**: The tenant validator accepts 11 locale codes, including `en-IN`, and provider adapters expose language mappings. That is interface support, not uniform speech-quality validation. System prompts, error fallbacks, and write-confirmation prompts remain English-centric (OV-008 planned).
* **Enterprise Operations Console (`omnivoice/static/`)**: Dual-theme UI operational. Historical call details runtime error resolved (OV-002); carrier connection URLs aligned with real FastAPI endpoints (OV-003); call transcripts and turn metrics visible. Premium operations surface (workspace, live calls, paginated history, call inspector, analytics, authenticated tenant SSE, and defensive best-effort telemetry) complete in OV-026.
* **Observability & Evaluation**: Structured JSON metrics logged upon call completion into SQLite (`data/omnivoice.db`). OV-006 server-observed per-stage latency instrumentation, benchmark collection tooling, and final baseline results are **COMPLETE** (56 valid turns / 6 sessions / 0 exclusions; `LIVE GATEWAY SERVER-LATENCY BENCHMARK`; see `docs/OV006_BENCHMARK_RESULTS.md`). Exotel live PSTN re-validation deferred due to credit/KYC constraints; physical acoustic mouth-to-ear latency and carrier transit not claimed. No live distributed tracing or OpenTelemetry instrumentation exists (OV-017 planned).

### Missing Subsystems (Planned / Not Implemented)
* **SaaS Billing & Metering**: Zero call minute accounting, zero payment gateway integration (Razorpay/Stripe), zero tier enforcement. Indicative tiers on landing page qualified as roadmap/pilot estimates.
* **Distributed Architecture**: No Redis or message broker; all active call sessions and WebSocket references reside in process RAM.
* **Production Database**: Uses local SQLite. No PostgreSQL support or database migration tooling (Alembic).
* **Call Audio Storage**: Zero audio recording persistence. Audio is streamed ephemerally in-memory and discarded.
* **Client SDKs**: No standalone Python or npm SDK packages currently exist in the repository; marketing code showcase displays direct REST API integrations (OV-004), and SDK packages remain planned for OV-018.
* **RBAC and accounts** (OV-035..OV-053, merged to `main`): account sign-in (hashed sessions, HttpOnly cookie, `Secure` per `OMNI_COOKIE_SECURE`, setup requires the admin token, login/setup rate limited). Four roles - owner, admin, operator, read-only - enforced per tenant (matrix in `docs/PHASE2_PRODUCT_CONTRACT.md`); the owner manages members through `/api/users` and the console Team page (OV-047, browser-checked); cookie-authenticated writes must be same-origin (CSRF); expired sessions are purged on a timer. Evidence: `tests/test_rbac.py` (API tests, no browser). Member create/access-change/password-reset/delete are recorded in `audit_log` with actor and time (OV-046; owner-only `GET /api/audit`, Team page "Recent activity"; passwords never stored; `tests/test_audit.py`). Tenant creation is audited too (OV-048); each change commits atomically with its audit row, and tool endpoint URLs/`auth_env` are hidden below admin. Entries older than `OMNI_AUDIT_RETENTION_DAYS` (default 365, confirmed by the owner 2026-12-07; 0 keeps forever) are purged. Members change their own password at `POST /api/auth/password` (current password required, other sessions signed out, audited as `user.password_changed`; OV-050). Also audited (OV-051): phone-line registration, tool registration, FAQ/document add and delete, and outbound dial requests (recorded before the carrier is called; callee numbers, endpoint URLs and FAQ answers are never stored). Also audited (OV-053): viewing a Vobiz/Exotel connection secret URL (recorded before the URL is returned) and each dial's outcome (`call.dial_submitted` / `call.dial_failed`, status and error class only) linked to its request by a `correlation_id`. Passwords are checked when set, not at sign-in: common, repeated, sequential or email-containing passwords are refused (OV-052); a forgotten owner password is reset on the server with `python -m omnivoice.reset_owner` (audited as `offline-reset`).

---

## 3. Known Bugs & Deficiencies

1. ~~**Console Call Session ID TypeError**~~: *(Resolved in OV-002)* In `omnivoice/static/app.js:629`, clicking a call record referenced `call.session_id.slice(...)`. Reconciled to use `(call.id || "").slice(...)` matching the API response schema.
2. ~~**Incorrect Carrier Webhook URL in Console**~~: *(Resolved in OV-003)* In `omnivoice/static/app.js:617`, the connection modal previously displayed a non-existent `/api/webhooks/...` path. Reconciled to fetch carrier-specific configurations from `/api/tenants/{tenant_id}/lines/{line_id}/connection` (`/telephony/twilio/{line_id}` for Twilio and `/ws/exotel/{line_id}/{stream_secret}` for Exotel) using configured `OMNI_PUBLIC_BASE_URL`.
3. ~~**Generation-Stage Turn-Taking Collisions**~~: *(Resolved in OV-005 / ADR-001)* Rapid sequential STT final fragments arriving before agent playback began previously triggered false interrupted turns and spurious carrier clears. Stabilized via bounded continuation coalescing and control-intent suppression.
4. ~~**Voice Synthesis Continuity / Choppiness**~~: *(Resolved in OV-023)* Streaming phrase synthesis, monotonic 20ms PCM framing, single-utterance TTS lifecycle, and punctuation normalization avoid boundary flushes. Live bidirectional telephony gateway validation passed; real carrier/PSTN re-validation deferred due to external Exotel trial credit/KYC constraint.
5. ~~**Conversational Limitation Loops**~~: *(Resolved in OV-024)* Grounded natural limitation policy, clarification value gating, repetition prevention, and next-best action safety verified via live telephony gateway validation; real PSTN re-validation deferred due to Exotel trial credit constraint.
6. **Exotel Token in URL Path**: In `omnivoice/app.py:465`, the streaming secret is passed in the URL path (`/ws/exotel/{line_id}/{token}`), risking exposure in proxy and intermediate gateway access logs.
7. **Database Lock Contention**: In `omnivoice/store.py:48`, all database operations are serialized through a single `asyncio.Lock()`, creating potential event loop latency spikes during concurrent call activity.

---

## 4. Current Deployment State

* **Local Machine**: Fully operational via `start.ps1` on Windows PowerShell and Unix (`uvicorn` on `http://127.0.0.1:8000`).
* **Docker**: Hardened in OV-027. Silero ONNX weights downloaded and verified during image build (`python -m omnivoice.cli models`), volume declared at `/app/data`, non-root execution (`omni:omni`).
* **Docker Compose**: `compose.yaml` mounts `./data:/app/data` for persistent SQLite storage.
* **Vercel**: Customer landing page is live at `https://omnivoice-self.vercel.app/`.
* **Backend Cloud Hosting**: Operational deployment standard established in `docs/DEPLOYMENT.md` (OV-027). Prepared for persistent single-worker cloud deployment on Railway / Fly.io with durable SSD volume mount.

---

## 5. Current Persistence Architecture

* **Engine**: Local file-based SQLite database via `aiosqlite` (`data/omnivoice.db`).
* **Configuration**: `PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;`.
* **Tables**: `tenants`, `knowledge`, `lines`, `tools`, `calls`, `actions`, `leads`, `demo_slots`, `demo_bookings`, `followups`, `users`, `sessions`, `tenant_members`, `audit_log`, `invites`, `doctors`, `appointment_slots`, `appointments`, `callback_requests`.
* **In-Memory Volatility**: Active call sessions (`services.active`), conversation history (rolling 20 turns), and FAISS vector indices exist strictly in local process memory. A process restart terminates all active calls.

---

## 6. Current Testing Baseline

* **Unit & Streaming Tests**: Automated tests via `pytest tests/` cover API, streaming, semantic resilience, and tenant-scoped operations (call filters, analytics, SSE auth/isolation).
* **Automated Release Gate**: `scripts/verify-dod.ps1` runs 6 deterministic gates (pytest, ruff, Next.js build, browser E2E, git hygiene, and whitespace check).
* **Current (2026-12-15, OV-093):** release gate `scripts/verify-dod.ps1` 6/6 with **618 passed** in pytest, ruff clean, Next.js build green, and 7 browser E2E scripts (`browser_check.py`, `browser_live_fallback.py`, `browser_clinic_console.py`, `browser_account_check.py`, `browser_team_check.py`, `browser_invite_check.py`, `browser_wizard_check.py`). All scripted/local/synthetic evidence; no new real PSTN call since 2026-10-26.
* **Browser Test**: Playwright E2E script `tests/browser_check.py` validates console login, tenant creation, FAQ addition, line setup, operations navigation, call inspector/timeline, filters, pagination, analytics, and responsive layout.
* **Model Check**: `tests/model_check.py` validates local Silero ONNX silence processing and FAISS retrieval.
* **Real Telephony Testing**: 3 authentic physical mobile handset calls completed and verified on live PSTN (OV-005); live bidirectional telephony gateway validated for OV-023 and OV-024 (real PSTN re-validation deferred due to external Exotel billing/KYC constraint).

---

## 7. Current MVP Frontier

The primary MVP technical validation hurdle (real PSTN carriage and turn-taking) is **RESOLVED**. The engineering status across recent milestones is:

1. ~~**Windows Release Gate Unblock & Semantic Resilience (OV-025)**~~: *(Resolved)* Lazy/resilient FAISS loading unblocking deterministic release gates on Windows hosts.
2. ~~**Premium Real-Time Operations Console (OV-026)**~~: *(Resolved)* Authenticated single-worker live event stream, workspace view, paginated call history, call inspector modal with latency badges, analytics, and best-effort defensive telemetry.
3. ~~**Voice Continuity & Natural TTS Pipelining (OV-023)**~~: *(Complete)* Live bidirectional telephony gateway validated; real PSTN re-validation deferred due to Exotel trial credit constraint.
4. ~~**Natural Dialogue & Graceful Limitation Handling (OV-024)**~~: *(Complete)* Live bidirectional telephony gateway validated; real PSTN re-validation deferred due to Exotel trial credit constraint.
5. ~~**Server Latency Instrumentation & Benchmark (OV-006)**~~: *(Complete)* Live Gateway Server-Latency Benchmark completed with 56 valid turns across 6 sessions (P50 turnaround 774.8 ms, fast-cache P50 261.1 ms, RAG P50 850.2 ms). Physical acoustic mouth-to-ear and PSTN network transit not claimed; Exotel live PSTN re-validation deferred.
6. **Persistent Cloud Backend Deployment (OV-027/OV-032)**: Container hardening and deployment instructions exist. The Railway validation milestone OV-032 is deferred on a checkpoint branch; no Railway service has been deployed or carrier cutover completed.

---

## 8. Final research and demo gate (OV-033)

**Completed evidence:** OV-006 server-side gateway latency; OV-011B 25-case deterministic action evaluation; OV-029 optional research-safe observability; OV-030 76-case live-model first-proposal evaluation; OV-031 12/12 deterministic voice scenarios and seven retained live-provider local-loopback attempts. These are distinct evidence classes. The [final research conclusion](research/FINAL_RESEARCH_CONCLUSION.md) states the defensible claim and limitations.

**MUST FIX before final local demo:** No current blocker was found in the 2026-10-17 local readiness smoke: server health/readiness/console HTTP 200, 12/12 deterministic scenarios, and one additional 20/20 live-provider local-loopback run with one confirmed booking and valid outbound frames. A failed actual pre-demo check on presentation day—unhealthy server/console, missing fixture, broken confirmation-to-single-booking path, or no deterministic fallback—would become a blocker. Do not present local loopback as physical PSTN. See the [smoke record and checklist](FINAL_DEMO_CHECKLIST.md).

**SHOULD FIX:** Investigate the unresolved sanitized Groq `protocol`/`exhausted` slot-stage event; improve prospective adjudication of ambiguous follow-up labels; measure naturalness/multilingual speech and provider variability with more repetitions. These do not negate the controlled passing fixtures.

**DEFER:** Latest physical agentic PSTN revalidation and acoustic mouth-to-ear latency; OV-039 Railway deployment (formerly OV-032) until account/plan readiness; PostgreSQL/Alembic, Redis, external CRM/calendar, production billing, SSO and external identity, distributed tracing and full multilingual validation. Historical OV-005 physical calls must remain labeled historical.
