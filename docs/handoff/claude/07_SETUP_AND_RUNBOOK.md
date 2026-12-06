# 07 — Setup and Runbook

Platform in use: Windows 11, PowerShell. Python 3.11 venv at `.venv` (3.11.9), Node 24.x for `landing/`. Dependencies pinned by `requirements.lock`; extras in `pyproject.toml`: `semantic` (fastembed), `mcp` (mcp==2.3.0), `research` (langfuse), `dev` (pytest, pytest-asyncio, ruff, playwright, mcp).

## Environment variables (names only — never print values)
`OMNI_ADMIN_TOKEN`, `OMNI_DATABASE`, `OMNI_PUBLIC_BASE_URL`, `OMNI_SARVAM_API_KEY`, `OMNI_GNANI_API_KEY`, `OMNI_STT_PROVIDER`, `OMNI_TTS_PROVIDER`, `OMNI_GROQ_API_KEY`, `OMNI_GROQ_MODEL`, `OMNI_STT_MODEL`, `OMNI_TTS_MODEL`, `OMNI_TTS_SPEAKER`, `OMNI_SILERO_MODEL`, `OMNI_SEMANTIC_ENABLED`, `OMNI_RESEARCH_OBSERVABILITY_ENABLED`, `OMNI_LANGFUSE_*`, `OMNI_EMBEDDING_MODEL`, `OMNI_EXOTEL_*`, `OMNI_TWILIO_*`, `OMNI_VOBIZ_AUTH_ID`, `OMNI_VOBIZ_AUTH_TOKEN`, `OMNI_ENABLE_OUTBOUND`, capacity/timeouts (`OMNI_MAX_CALLS`, `OMNI_TENANT_MAX_CALLS`, `OMNI_MAX_CALL_SECONDS`, …), `OMNI_MCP_*`. A template is `.env.example` (committed). The real `.env` is git-ignored and is **not** part of this package; the user must recreate it on a new machine from their own secret store.

## Local run
```powershell
cd C:\Projects\OMNIVOICE
.\.venv\Scripts\python.exe -m omnivoice.cli models   # downloads Silero ONNX if absent (models/ is git-ignored)
.\start.ps1                                          # local server on http://127.0.0.1:8000
```
First console visit shows "Create your operator account" while no user exists (setup needs the admin token); otherwise sign in. The owner manages members under Team; API-token connection is still available.

## Final demo (Vobiz, Windows)
`.\demo.ps1 -Reset` → waits for "OMNIVOICE DEMO READY"; `.\demo-status.ps1`; `.\demo-stop.ps1`. Details: `docs/FINAL_DEMO_STARTUP.md`, `FINAL_DEMO_RUNBOOK.md`, `FINAL_DEMO_CHECKLIST.md`, `FINAL_DEMO_SCRIPT.md`. Uses a Cloudflare Quick Tunnel and a synthetic demo tenant (`scripts/seed_demo.py`, `reset_demo.py`). Vobiz preflight: `scripts/vobiz_demo_preflight.py`, `scripts/check_vobiz_answer_url.py`. Carrier details: `docs/integrations/VOBIZ.md`. Calling a real number costs carrier minutes and needs the user's presence — never place calls autonomously.

## Test and release gates
```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -q
.\.venv\Scripts\python.exe -m ruff check omnivoice tests
.\.venv\Scripts\python.exe tests/browser_check.py         # Playwright; starts a loopback server
git diff --check
powershell -ExecutionPolicy Bypass -File .\scripts\verify-dod.ps1   # 6 gates incl. Next.js build
```
Last observed (2026-12-06): `verify-dod.ps1` 6/6 (445 passed, ruff clean, landing build, three browser checks: console, account, team); GitHub CI green on main (run 47626349544).

Forgotten owner password (run on the server, with the app stopped or running): `python -m omnivoice.reset_owner` prompts for a new password twice (policy applies), signs the owner out everywhere and records an `offline-reset` audit row. It never creates a database.

## Docker / Railway
`docker build` uses `Dockerfile` (single worker, `/app/data` volume). `docs/DEPLOYMENT.md` lists env contract and Railway/Fly/VPS notes. **No Railway project exists.** `PORT` handling passed a static source audit (see doc 03) but is not yet proven on Railway. Before first deploy verify: Railway public networking uses the injected `PORT`, volume mount at `/app/data`, `OMNI_PUBLIC_BASE_URL`, WSS/SSE through the proxy, `/healthz` and `/readyz`, SQLite backup, rollback plan.

## Evidence/benchmark scripts
`scripts/collect_live_benchmark.py`, `export_latency_metrics.py`, `summarize_latency_metrics.py`, `evaluate_agent_tools.py`, `evaluate_agent_workflows.py`, `evaluate_live_agent_selection.py`, `rehearse_*`. Live ones spend provider quota; confirm with the user first.

## Safety
Never commit `.env`, tokens, carrier stream URLs, raw transcripts or customer knowledge (CONTRIBUTING, git hygiene rule). `data/omnivoice.db` and `logs/` may contain real call data — do not open for content or copy.
