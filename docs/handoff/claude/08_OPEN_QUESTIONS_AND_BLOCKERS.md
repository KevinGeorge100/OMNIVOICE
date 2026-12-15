# 08 — Open Questions, Blockers and Discrepancies

## Blockers (external or decision-bound)
1. **Cloud deployment (`OV-039`, `docs/DEPLOYMENT_PLAN.md`):** Nothing is deployed. Blocked on `D0` owner decisions (provider/region: Railway vs Fly Mumbai vs Bangalore VPS; monthly budget + cap; custom domain or host URL; `OMNI_ADMIN_TOKEN` custody) and spend approval.
2. **Exotel real-PSTN re-validation:** trial credit exhausted; further credit needs commercial GST/KYC (project docs). BLOCKED.
3. **Real-phone booking journey evidence (`OV-040`):** none retained; needs a live Vobiz number, carrier credit, spend approval, and the user present. PENDING.
4. **Vobiz outbound / AMD / busy handling:** unverified. PENDING.
5. **Clinic pilot prerequisites:** DPDP Act 2023 legal/consent/retention review (**UNKNOWN**), Malayalam/Hindi unvalidated, no live human call transfer (`request_callback` only), no HIS/EHR integration.
6. **Paper 1 submission:** open owner items (author email, guide co-authorship, venue, AI-assistance wording, FlexDuo provenance, repo link/licence/commit hash, similarity report, guide review).

## Open product decisions (do not decide silently)
See `docs/DEPLOYMENT_PLAN.md` section 7 (`D0` decisions), `docs/ONBOARDING_PLAN.md` section 7 (forced password change on first login requires a schema change), and `02_PHASE2_PRODUCT_CONTRACT.md` (language matrix, outbound dialing).
Also: what to do with the remaining unmerged branches, the stash, and the two extra worktrees under `.codex/`.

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
