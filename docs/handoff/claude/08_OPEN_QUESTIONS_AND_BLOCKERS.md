# 08 — Open Questions, Blockers and Discrepancies

## Blockers (external or decision-bound)
1. **Railway deployment (OV-032/OV-027)**: deferred until account/plan readiness; prep on unmerged branch; nothing deployed. BLOCKED.
2. **Exotel real-PSTN re-validation**: trial credit exhausted; further credit needs commercial GST/KYC (project docs). BLOCKED.
3. **Real-phone booking journey evidence**: none retained; needs a live carrier number, provider quota and the user present. PENDING.
4. **Vobiz outbound / AMD / busy handling**: unverified. PENDING.

## Open product decisions (do not decide silently)
See the end of `02_PHASE2_PRODUCT_CONTRACT.md`: verified carrier; language matrix; RBAC role semantics; appointment model; outbound in launch gate; Railway region; whether `docs/PRD.md` is superseded.
Also: what to do with the 4 unmerged branches, the stash, and the two extra worktrees under `.codex/`.

## Open technical questions
- Does the Dockerfile CMD bind Railway's `PORT`? **RESOLVED for static configuration: PASS.** `CMD ["omnivoice", "serve", "--host", "0.0.0.0"]` has no `--port`; `omnivoice/cli.py` defaults `--port` to `int(os.environ.get("PORT", "8000"))` at runtime and hands host/port to uvicorn; `EXPOSE 8000` is metadata only; no hardcoded override, ARG/ENV `PORT`, or Railway/entrypoint config exists. Caveat: this is a source audit, **not** a successful Railway deployment. Still requiring deployment verification: public networking, WSS, SSE, `/healthz`, persistent storage at `/app/data`. (A non-numeric `PORT` would crash startup; Railway injects a number.)
- Login throttling and CSRF: implemented (OV-038). The `Secure` cookie flag is configurable (`OMNI_COOKIE_SECURE`, OV-035). Still open: password policy beyond length and an offline owner-password reset (OV-052).
- Which Groq model is configured at runtime (code default `llama-3.1-8b-instant`; research used `openai/gpt-oss-20b`).
- Whether CodeRabbit CLI remains part of the workflow.
- Mapping of the six required failure scenarios to existing tests: not verified.
- Exotel stream secret in URL path (OV-020) and `store.py` global lock (known deficiencies #6, #7).

## Documentation ↔ code discrepancies (verified)
| # | Documentation says | Code/working tree shows |
|---|---|---|
| 1 | PROJECT_STATUS §2: RBAC is binary, "no user accounts, teams or audit logs"; persistence tables listed without users/sessions/tenant_members | RESOLVED: users, sessions, tenant_members, audit_log, four roles and member management are merged (OV-035/038/046); PROJECT_STATUS updated. |
| 2 | PROJECT_STATUS §6: 279 tests passed | RESOLVED: counts are tracked per iteration in `docs/process/ITERATION_PLAN.md`; the last gate run was 417 passed (2026-12-05). |
| 3 | BACKLOG: OV-034 "pending review and merge"; OV-033 "pending independent review and merge" | `task/OV-034-console-v2` is an ancestor of `main`; local branch `task/OV-033-…` does not exist (merge state of OV-033 UNKNOWN, though its docs exist in this tree). |
| 4 | `docs/DEPLOYMENT.md` architecture diagram lists carriers [Exotel] [Twilio] and `/ws/exotel` only | Vobiz is the current path (`/ws/vobiz/...`, `/webhooks/vobiz/...`) and not in that diagram. |
| 5 | `docs/ROADMAP.md` "PHASE 2 — Reliability" | New "Phase 2 (product)" plan has a different meaning and is not in the repo. |
| 6 | PRD v1.5 positions OmniVoice as a general enterprise voice AI infrastructure platform | Phase 2 narrows to an inbound receptionist for Indian service businesses. |
| 7 | DEVELOPER_GUIDE/PROJECT_STATUS mention bookings only inside the sales tools | RESOLVED: the bookings endpoint and console table are merged (OV-035). |
| 8 | `.agents/rules` and PROJECT_STATUS speak of "Antigravity" | Work is moving to Claude Code; there was no root `AGENTS.md`/`CLAUDE.md` before this handoff. |
| 9 | Config default LLM `llama-3.1-8b-instant` | Research docs report `openai/gpt-oss-20b`. |

## Inaccessible or absent inputs
- `plan.md` (copilot session state): **accessible**, read.
- External base paper: not present in repo.
- Gitignored personal docs (`INTERIM_REVIEW_2`, budget, personas, vision, `LIVE_TEST_SETUP`, `ORIGINAL_PROPOSAL`) exist locally but were intentionally not read or packaged.
- OV-006 raw per-turn data: not tracked.
- Any previous ChatGPT/Antigravity conversation: not available; nothing here relies on it.
