# 00 — READ ME FIRST (OmniVoice → Claude Pro / Claude Code handover)

Prepared: 2026-12-02 by Claude Code (migration-preparation task; no application code was changed). Refreshed 2026-12-06 after OV-035..OV-053 merged (see doc 01 "Current state").
Everything here was derived from the repository as found on that date. Anything not verified is marked **UNKNOWN**.

## What OmniVoice is
A single-worker, asynchronous Python 3.11 (FastAPI/uvicorn) voice application and media server. It bridges carrier WebSocket media streams (Exotel, Vobiz; Twilio adapter unverified on PSTN) to cloud speech/LLM providers (Sarvam default or Gnani for STT/TTS, Groq for LLM), with a local Silero VAD, FAISS-backed tenant knowledge retrieval, a confirmation-gated action/tool engine, SQLite persistence and a static Operations Console.

## Reading order
1. `01_CURRENT_STATE.md` — exact Git state and what is really implemented.
2. `02_PHASE2_PRODUCT_CONTRACT.md` — approved Phase 2 direction vs. what exists.
3. `03_ARCHITECTURE.md` — subsystem map with status labels and file paths.
4. `04_TECHNICAL_DECISIONS.md` — decisions already made (do not silently reverse).
5. `05_RESEARCH_AND_EVIDENCE.md` — evidence classes; what may and may not be claimed.
6. `06_BACKLOG_AND_DEPENDENCIES.md`, `08_OPEN_QUESTIONS_AND_BLOCKERS.md`.
7. `07_SETUP_AND_RUNBOOK.md`, `09_MIGRATION_GUIDE.md`, `10_FIRST_SESSION_PROMPT.md`.

## Five facts to internalise
1. **Refreshed 2026-12-05.** Account sign-in, bookings, four-tier roles with owner member management (API and console Team page), CSRF checks, session purge, an owner-readable audit trail, self-service password change, GitHub CI and the Meta-style process (`docs/process/`) are **merged to `main` and pushed**. Work happens on short-lived `task/OV-XXX` branches off `main`. `report_assets/` and the handoff ZIP are untracked; preserve them. All of this is scripted/local test evidence, not production or real-call evidence.
2. `docs/PROJECT_STATUS.md`, `docs/BACKLOG.md` and `docs/process/ITERATION_PLAN.md` are current through OV-053; `docs/PRD.md` and `docs/DEPLOYMENT.md` carry reconciliation notes (OV-043). Check doc 08 for remaining discrepancies.
3. Railway deployment (OV-032) has **never been done**; its prep lives on an unmerged branch (`task/OV-032-cloud-deployment`).
4. Real-PSTN evidence is thin: 3 historical Exotel calls (OV-005) and **one** controlled Vobiz call (2026-10-26, no business action). Latency numbers are server-side gateway numbers, not mouth-to-ear.
5. Never describe local-loopback, synthetic or scripted results as real PSTN results.

## Handoff boundary
This package contains documentation only. No secrets, `.env`, databases, recordings, transcripts or logs are included or were read for content.
