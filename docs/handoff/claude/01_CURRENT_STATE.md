# 01 — Current State (refreshed 2026-12-05; section A and "Working tree" are the 2026-12-02 handoff snapshot, kept as history)

## Current state (2026-12-05, verified)
| Item | Value |
|---|---|
| Branch / HEAD | `main` at the OV-053 merge (`3557579`) = `origin/main`; work on `task/OV-XXX` branches |
| CI | GitHub Actions `ci` green on `main`, run 47626349544 (ruff, `python -m pytest`, landing build) |
| Release gate | `scripts/verify-dod.ps1` 6/6 on 2026-12-06: 445 passed, ruff clean, landing build, `browser_check.py` + `browser_account_check.py` + `browser_team_check.py` (a local gate run, not CI) |
| Merged since handoff | OV-035 account auth + bookings, OV-036 Phase 2 contract, OV-037 failure-scenario suite, OV-038 RBAC + CSRF + session purge, OV-041 CI, OV-044 CI hygiene, OV-046 audit trail, OV-047 console Team panel, OV-048 atomic changes/tool redaction/audit retention, OV-050 self-service password change, OV-051 audit of config changes, OV-052 password policy + offline owner reset, OV-053 audit of secret views and dial outcomes, OV-043 docs reconciliation, process docs under `docs/process/` |
| Still open | OV-039 Railway (blocked on account/plan); OV-040 real-phone acceptance (needs owner and provider quota); OV-042 branch/worktree decisions; OV-054 Iteration 4 close (this refresh); open decisions: language matrix, deploy target, appointment model, outbound dialing |
| Untracked | `report_assets/` and `docs/handoff/omnivoice-claude-handoff.zip` (do not touch) |
| Branches | merged `task/OV-046..051` branches still exist locally (deletable once the owner agrees); `codex/*`, `feat/conversation-naturalness`, `task/OV-023/024/032` remain; not in `main` (verified with `merge-base --is-ancestor`): `task/OV-032-cloud-deployment`, `codex/kookoo-carrier-adapter`, `feat/conversation-naturalness`, `codex/brand-logo-preservation`; stash `stash@{0}` and two `.codex` worktrees remain |

## A. Verified repository facts (2026-12-02 handoff snapshot; superseded where the table above differs)
| Item | Value |
|---|---|
| Path | `C:\Projects\OMNIVOICE` |
| Branch | `codex/final-demo-booking` (no upstream configured; never pushed) |
| HEAD | `264044896557eb435c2cdf05e449b5899f157192` — `fix(demo): ground live booking in seeded availability` (2026-10-27 20:16 +0530) |
| vs `main` | `main` = `b65f10c` (tracks `origin/main`); HEAD is 2 commits ahead, 0 behind |
| Staged files | none |
| Remote | `origin` → `https://github.com/KevinGeorge100/OMNIVOICE.git` (no embedded credentials seen) |
| Tags | none |
| Stash | `stash@{0}` on `codex/vobiz-carrier-adapter`: "park prior console brand palette before Vobiz finalization" |
| Worktrees | `C:/Users/Asus/.codex/worktrees/final-demo-readiness/OMNIVOICE` (`codex/vobiz-carrier-clean` @1725e53); `C:/Users/Asus/.codex/worktrees/kookoo-carrier-adapter/OMNIVOICE` (`codex/kookoo-carrier-adapter` @7682fe0) |
| Python | system 3.12.10; project `.venv` 3.11.9 (Dockerfile uses 3.11-slim) |
| Node | v24.20.0 |
| Ruff (`omnivoice tests`) | passes (run during handoff prep, read-only) |
| Pytest | 340 passed (run in `.venv`, working tree as found + docs edit) |

### Working tree (HISTORICAL: the 2026-12-02 handoff snapshot; this work is long since merged)
Modified: `docs/DEVELOPER_GUIDE.md`, `omnivoice/app.py`, `omnivoice/models.py`, `omnivoice/static/app.js`, `omnivoice/static/index.html`, `omnivoice/static/operations.js`, `omnivoice/store.py`, `tests/test_api.py`.
Untracked: `report_assets/` (≈1.1 MB screenshots; intentionally untouched; not part of the feature). After this handoff task, `docs/handoff/` and a root `CLAUDE.md` are additionally untracked.

What that code did at handoff time (inspected and tested then; merged later as OV-035):
- Account auth: `GET /api/auth/status`, `POST /api/auth/setup` (first owner only, 409 afterwards), `/login`, `/logout`; PBKDF2-SHA256 (200k) password hashes; session token stored hashed; HttpOnly `omni_session` cookie (12 h, or 30 d with "remember"). New tables `users`, `sessions`, `tenant_members`.
- `identity()` accepts Bearer (admin token or tenant token) **or** session cookie; owner/admin → admin access; other users limited to tenants in `tenant_members`.
- `GET /api/tenants/{id}/bookings` + "Confirmed bookings" table in the console.
- Tests: `test_account_setup_login_status_and_logout`, bookings assertions in `tests/test_api.py`.
- Update 2026-12-03 (OV-035, branch `task/OV-035-account-auth-bookings`): the cookie `Secure` flag is now configurable (`OMNI_COOKIE_SECURE`, default `auto` = Secure on HTTPS requests); the console again offers the API-token "Connect console" path; a sign-in-after-reload bug was fixed; `tests/browser_account_check.py` was added; the release gate passed 6/6 with 345 tests. The statements below about the branch and uncommitted state describe the state at handoff time.
- Gaps at handoff time (all closed since by OV-038/046/047/050): member provisioning, operator/read-only roles, login rate limits and CSRF checks.
- A paragraph describing these auth endpoints was added to `docs/DEVELOPER_GUIDE.md` in the session immediately before this handoff (documentation only).

### Recent history (newest first)
`2640448` ground live booking in seeded availability · `3de0ae2` one-click Vobiz final demo launcher · `b65f10c` record first controlled Vobiz PSTN call (= main) · `361e528` tolerate transient carrier ingress bursts · `1725e53` prepare controlled PSTN demo · `3d5038e` validate/preflight protected answer URL · `40f6cde` Vobiz number registration in console · `906b817` Vobiz adapter · `eae5e29` console v2.

### Local branches (upstream status)
Only `main` tracks a remote. All `codex/*`, `task/*`, `feat/conversation-naturalness` branches are local-only (no upstream): `codex/brand-logo-preservation`, `codex/final-demo-booking` (current), `codex/final-demo-launcher`, `codex/final-demo-readiness`, `codex/kookoo-carrier-adapter`, `codex/vobiz-carrier-adapter`, `codex/vobiz-carrier-clean`, `codex/vobiz-live-ingress-backpressure`, `feat/conversation-naturalness`, `task/OV-023-voice-continuity`, `task/OV-024-natural-dialogue`, `task/OV-032-cloud-deployment` (@9fe8240, **not** in main/HEAD), `task/OV-034-console-v2` (in main).
Not contained in main or HEAD (verified with `merge-base --is-ancestor`): `task/OV-032-cloud-deployment`, `codex/kookoo-carrier-adapter`, `feat/conversation-naturalness`, `codex/brand-logo-preservation`. Others were not individually checked → UNKNOWN.

### Agent instruction files
No root `AGENTS.md` or `CLAUDE.md` existed before this handoff. Existing: `.agents/rules/{development_workflow,git_hygiene,task_execution,theme_preference}.md`, `.agents/skills/{release-gate,telephony-validation,tenant-security-audit}/SKILL.md`, `landing/AGENTS.md`, `landing/CLAUDE.md` (Next.js agent-rules block; `@AGENTS.md`).

## B. Historical Phase 1 achievements (labelled by evidence class)
- OV-005: 3 physical handset calls over Exotel (historical): inbound lifecycle, ~250 ms greeting, STT→RAG→LLM→TTS loop, barge-in, SQLite telemetry. ADR-001 turn-taking stabilisation.
- OV-006: server-side gateway latency, 56 turns / 6 sessions, local harness (not PSTN).
- OV-009/010: provider recovery and overload controls (local fault injection). OV-023/024: voice continuity and natural dialogue (gateway-validated; real PSTN re-validation deferred – Exotel trial credit/KYC).
- OV-011A/B, 029, 030, 031: tool/MCP foundation, sales workflow, Langfuse, 76-case live-model proposal evaluation, 12 deterministic voice scenarios. OV-033 consolidation; OV-034 console v2.
- Vobiz adapter + **one** controlled real inbound PSTN call on 2026-10-26 (greeting + one answer, 2 turns, 1 barge-in, 0 actions).

## C. Phase 2 implementation actually completed
Merged to `main` (scripted/local evidence only; nothing here is real-call evidence): Phase 2 contract (OV-036), the six failure scenarios as regression tests (OV-037), account auth and bookings (OV-035), four-tier RBAC with CSRF and session purge (OV-038), owner Team panel (OV-047), audit trail with atomic writes and retention (OV-046/048/051), self-service password change (OV-050). Not done: Railway deployment (OV-039) and the real-phone acceptance journey (OV-040).

## D. Remaining work
See `06_BACKLOG_AND_DEPENDENCIES.md` and `08_OPEN_QUESTIONS_AND_BLOCKERS.md`.

## E. Doc/code discrepancies
See section at the end of `08_OPEN_QUESTIONS_AND_BLOCKERS.md`.

## Update 2026-12-13 (research evaluation)
- Tests: 543 pass; release gate `scripts/verify-dod.ps1` 6/6; CI green on `main` after OV-073.
- New modules: `omnivoice/confirmation*.py`, `audio_degrade.py`, `failure_attribution.py`, `eval_reliability.py`; scripts `run_experiment_a_stage2.py`, `analyse_experiment_a.py`, `run_fault_matrix.py`.
- Experiment A stage 2 has **no recorded data**; it waits on three speakers, guide sign-off and approved paid STT calls.
- Paper 1 is prepared, not submitted. Open owner decisions: author email, guide as co-author, venue, repository link and commit hash, similarity report.

## Update 2026-12-13 (OV-075 live-call polling fallback)
- Console live calls now fall back to polling `calls?status=active` every 5 s if the SSE stream is silent for 6 s (`omnivoice/static/operations.js`). Cause: a Cloudflare quick tunnel accepted `/api/tenants/{id}/events` (HTTP 200) but delivered no bytes; direct localhost works. Quick-tunnel login, cookie (`Secure`, `HttpOnly`) and 401 on unauthenticated API worked; remote first-run setup returned 403.
- New `tests/browser_live_fallback.py` (stalled stream + healthy control) runs in gate 4 of `scripts/verify-dod.ps1`. Merged to `main` at `52c4d47`, CI green. Not re-tested through a real tunnel after the change.
- Carrier webhooks and `/ws/...` media sockets through a tunnel are **UNKNOWN** (not tested).

## Update 2026-12-15 (OV-078..OV-093: clinic, research R2/R3, client onboarding & staff management)
- **Branch / HEAD:** `main` at `09d2b2d` (OV-093 merged and pushed; `scripts/verify-dod.ps1` 6/6 gates: **618 passed**, ruff clean, Next.js build green, 7 browser E2E checks).
- **Clinic features (OV-078..OV-081):** Clinic appointment tools (`omnivoice/appointments.py`), fixed 112 emergency keyword redirect (`omnivoice/emergency.py`, not triage), console clinic desk (`OV-080`), and keyed non-reversible `cid:` caller-ID resolution + scripted Vobiz E2E test (`tests/test_clinic_call_e2e.py`). Synthetic/scripted evidence only; no real clinic, patient, HIS integration, human transfer, or Malayalam/Hindi validation.
- **Research R2/R3 (OV-082..OV-086):** 42-case clinic fault matrix + 15 hostile-proposal cases (0 write-safety violations), simulated H-clinic content-bearing confirmation study (`omnivoice/confirmation_content.py`), and Paper 1 updated (still unsubmitted; open owner placeholders remain).
- **Client onboarding & staff (OV-087..OV-091, OV-093):** One-time invite links (`invites` table) and `client-owner` role (`OV-088`), clinic setup checklist wizard (`OV-089`), client-facing sign-in with `"Platform admin? Connect with a token"` toggle (`OV-090`), guided 3-step first-run setup with `POST /api/auth/setup/check` (`OV-091`), and `client-owner` Staff list/remove (`GET`/`DELETE /api/tenants/{id}/staff`, `OV-093`). Forced password change on first login is not built (needs schema approval).
- **Deployment plan (OV-039):** `docs/DEPLOYMENT_PLAN.md` defines `D0`–`D8`. **Nothing is deployed**; `D0` owner decisions (provider/region, monthly budget + cap, custom domain, admin token custody) and spend approval remain open.
