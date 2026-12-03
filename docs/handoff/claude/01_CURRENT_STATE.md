# 01 — Current State (refreshed 2026-12-03; sections A and "Working tree" are the 2026-12-02 handoff snapshot)

## Current state (2026-12-03, verified)
| Item | Value |
|---|---|
| Branch / HEAD | `main` at `05cee54` (OV-044) = `origin/main`; work on `task/OV-XXX` branches |
| CI | GitHub Actions `ci` green on `main`, run 47058824140 (ruff, `python -m pytest`, landing build) |
| Release gate | `scripts/verify-dod.ps1` 6/6 on 2026-12-03: 348 passed, ruff clean, landing build, `browser_check.py` + `browser_account_check.py` (this is a local gate run, not CI) |
| Merged since handoff | OV-035 account auth + bookings (hardened after independent review), OV-041 CI (plus a test deflake), OV-044 CI hygiene, process docs under `docs/process/` |
| Still open | OV-038 (role enforcement, member provisioning, member tenant list, Origin/CSRF, session purge); OV-032/039 Railway deployment (blocked on account); Phase 2 items OV-036..OV-043 |
| Untracked | `report_assets/` (do not touch) |
| Deleted | merged `task/*` branches (OV-034, OV-035, OV-041 x3); `codex/*` and unmerged `task/OV-032-cloud-deployment` remain |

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

### Working tree (uncommitted)
Modified: `docs/DEVELOPER_GUIDE.md`, `omnivoice/app.py`, `omnivoice/models.py`, `omnivoice/static/app.js`, `omnivoice/static/index.html`, `omnivoice/static/operations.js`, `omnivoice/store.py`, `tests/test_api.py`.
Untracked: `report_assets/` (≈1.1 MB screenshots; intentionally untouched; not part of the feature). After this handoff task, `docs/handoff/` and a root `CLAUDE.md` are additionally untracked.

What the uncommitted code does (inspected, tested, **not committed**):
- Account auth: `GET /api/auth/status`, `POST /api/auth/setup` (first owner only, 409 afterwards), `/login`, `/logout`; PBKDF2-SHA256 (200k) password hashes; session token stored hashed; HttpOnly `omni_session` cookie (12 h, or 30 d with "remember"). New tables `users`, `sessions`, `tenant_members`.
- `identity()` accepts Bearer (admin token or tenant token) **or** session cookie; owner/admin → admin access; other users limited to tenants in `tenant_members`.
- `GET /api/tenants/{id}/bookings` + "Confirmed bookings" table in the console.
- Tests: `test_account_setup_login_status_and_logout`, bookings assertions in `tests/test_api.py`.
- Update 2026-12-03 (OV-035, branch `task/OV-035-account-auth-bookings`): the cookie `Secure` flag is now configurable (`OMNI_COOKIE_SECURE`, default `auto` = Secure on HTTPS requests); the console again offers the API-token "Connect console" path; a sign-in-after-reload bug was fixed; `tests/browser_account_check.py` was added; the release gate passed 6/6 with 345 tests. The statements below about the branch and uncommitted state describe the state at handoff time.
- Remaining gaps: **no code path inserts into `tenant_members`**, so non-admin members cannot actually be created; roles `operator`/`read-only` do not exist; no auth rate-limit specific to login (generic limiter state UNKNOWN for these routes); no CSRF token (SameSite=lax only).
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
Almost none is *attributable to Phase 2* as a named effort: no Phase 2 plan exists in the repo (see doc 02). Related post-OV-034 work that moves toward the contract: Vobiz adapter/preflight/launcher, grounded demo booking (committed); account login, bookings API/console list (uncommitted).

## D. Remaining work
See `06_BACKLOG_AND_DEPENDENCIES.md` and `08_OPEN_QUESTIONS_AND_BLOCKERS.md`.

## E. Doc/code discrepancies
See section at the end of `08_OPEN_QUESTIONS_AND_BLOCKERS.md`.
