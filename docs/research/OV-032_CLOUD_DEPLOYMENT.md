# OV-032 — Cloud Deployment and Remote Validation

**Status:** Deferred to the final research milestone by the project owner (2026-10-17); Railway account plan activation is pending. No cloud deployment or remote test has occurred.

**Starting revision:** `3e37f66c542917c346d3f86cc9eeb37920c6e146` on clean `main`, matching `origin/main`.

## 1. Objective

Deploy the existing single-worker OmniVoice research application on Railway and validate public HTTPS/WSS, health/readiness, console, synthetic non-PSTN voice and read-tool flows, restart behavior, and safe logging. Physical PSTN calling is outside this milestone.

## 2. Cloud platform and current result

Railway is the selected platform. The Railway CLI authenticated successfully. Creating an `OMNIVOICE` project in the user's workspace was rejected with: “Your trial has expired. Please select a plan to continue using Railway.” The dashboard also displayed “Trial Ended.” No project, service, domain, deployment, or volume was created for OV-032. Selecting or paying for a plan requires the account owner; no billing action was taken.

## 3. Deployment architecture and service configuration

The intended deployment is one Dockerfile-built FastAPI/Uvicorn service with one worker, no media proxy, and Railway TLS forwarding HTTP and WSS to `0.0.0.0:$PORT`. The Dockerfile uses a non-root `omni` user, builds the Silero ONNX model into the image, and starts `omnivoice serve`. OV-032 changed the CLI's default port to Railway's `PORT` when set and removed the Dockerfile's fixed `--port 8000` argument. The local default remains 8000. This launch behavior passed a deterministic regression test; the image has not been built or launched on Railway. The local Docker daemon was unavailable, so a local container build was also not completed.

Process-local call, capacity, VAD, and retrieval state applies only to this one instance. Do not scale replicas against the same SQLite file. In-flight sessions do not survive a restart.

## 4. Environment categories

| Category | Variables | Current interpretation |
| --- | --- | --- |
| Boot and administration | `OMNI_DATABASE`, `OMNI_ADMIN_TOKEN`, `OMNI_PUBLIC_BASE_URL` | The app can boot with defaults, but `/readyz` requires a nonempty admin token. A writable database location is required for boot. Public base URL should match the assigned domain before carrier configuration. |
| Voice providers | `STT_PROVIDER`, `TTS_PROVIDER`, `GNANI_API_KEY` or `OMNI_SARVAM_API_KEY`, `OMNI_GROQ_API_KEY`, `OMNI_GROQ_MODEL` | `/readyz` requires the selected speech provider key, Groq key, and a valid Silero model. Local configuration has Gnani/Groq credentials; they were not sent to Railway. |
| Optional observability | `OMNI_RESEARCH_OBSERVABILITY_ENABLED`, `OMNI_LANGFUSE_PUBLIC_KEY`, `OMNI_LANGFUSE_SECRET_KEY`, `OMNI_LANGFUSE_BASE_URL` | Disabled by default. The base Docker install does not include the optional `research` extra; enable it only after packaging and cloud validation. |
| Optional telephony | `OMNI_EXOTEL_*`, `OMNI_TWILIO_*`, `OMNI_ENABLE_OUTBOUND` | Not required for this non-PSTN smoke. Outbound remains disabled. |

No secret values are recorded here or in the JSON evidence.

## 5. Persistent storage

The intended SQLite path is `/app/data/omnivoice.db` on a Railway volume mounted at `/app/data`. A volume was not created because the account cannot create the project. Persistence across restart or redeploy is therefore **not verified**. The container's `VOLUME` declaration alone is not evidence of Railway durability.

## 6. Health and readiness

The code exposes `GET /healthz` for process liveness and `GET /readyz` for configured voice readiness. Readiness does not depend on temporary capacity saturation. Existing local API tests cover their response behavior, and the full local pytest suite passed 280 tests. No remote HTTP status, response, or latency was measured.

## 7. Operations Console

The FastAPI app mounts its packaged static assets and serves the console at `/`; `/api/status` requires a bearer token. Local browser E2E is part of the release gate. Remote page, asset, authentication, and source-exposure checks are **not run**.

## 8. Public WSS

The app defines `/ws/exotel/{line_id}/{token}`, `/ws/audio/{line_id}/{token}`, `/ws/audio`, and `/ws/twilio`. A public TLS/WSS handshake, authorized session, unauthorized rejection, and clean remote session closure are **not run**. No carrier stream secret was sent or recorded.

## 9. Remote non-PSTN voice/provider smoke

**Not run.** The requested Gnani Prisma STT → Groq `openai/gpt-oss-20b` → Gnani Timbre TTS → carrier-frame sequence cannot be tested remotely without a deployed service. Local provider configuration is present, but it is not remote evidence. No external CRM/calendar write was attempted.

## 10. Remote sales-agent read smoke

**Not run.** The intended synthetic prompts are “Have I spoken with your team before?” (`lookup_lead`) and/or “Do you have a demo Friday afternoon?” (`check_demo_slots`) against an isolated tenant fixture. Correct routing, tenant isolation, and read result have not been verified in cloud.

## 11. Langfuse

**Not run for OV-032.** Langfuse is supplemental and optional. No deployment-generated observation exists. Earlier OV-029 local/remote research evidence remains separate.

## 12. Restart and redeploy

**Not run.** There is no Railway service to restart. Recovery, readiness return, console reload, and SQLite survival remain unknown.

## 13. Security audit

Local source review confirms `.env` is excluded from Docker context, Uvicorn raw URL access logs are disabled, and management status requires bearer authentication. No remote checks for `.env`, database download, static traversal, debug traces, unauthenticated writes, or Railway logs have run. These local controls are not a public deployment security verdict.

## 14. Telephony readiness

The carrier WebSocket routes exist in code. Public TLS, WSS routing, and stream-secret handling through Railway are unverified. **Carrier endpoint: not remotely ready/validated. PSTN: NOT RUN.** Historical OV-005 physical-call evidence is unrelated to this cloud deployment.

## 15. Remote latency

No remote health, readiness, console, or transcript-to-first-carrier-frame timing samples exist. Do not infer mouth-to-ear PSTN latency from local server metrics.

## 16. Local validation

- Targeted deployment test: 1 passed.
- Agent/sales/resilience/Gnani/streaming focused tests: 119 passed.
- Full pytest: 280 passed, one Starlette/AnyIO deprecation warning.
- Ruff: passed. Browser E2E: 20/20 passed. Definition-of-Done release gate: 6/6 passed. `git diff --check`: passed. CodeRabbit review: no findings (four tracked files reviewed).
- Docker build: unavailable because Docker Desktop's Linux engine was not running.

## 17. Limitations and next action

Complete the remaining local engineering and evaluation work first. When the owner is ready for the final Railway milestone, activate a plan, create one service, attach `/app/data` volume, configure only required cloud variables, deploy from the task branch or local upload, generate a domain, and run the full remote acceptance sequence. Do not merge or claim OV-032 complete until that evidence exists.

## 18. Conclusion

**OV-032 acceptance: NOT MET; DEFERRED.** The port-binding defect is locally fixed and tested, but Railway rejected project creation before deployment. Public service and provider behavior remain unmeasured.
