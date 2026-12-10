# Iteration Plan

Process: `ENGINEERING_PROCESS.md`. One section per iteration, newest first. Statuses: Planned / In Progress / Blocked / Done.

## Iteration 5 — proposed 2026-12-06 (needs owner confirmation of scope)
**Goal:** unblock real-world acceptance: settle the open owner decisions, then deploy (OV-039) and run the real-phone acceptance (OV-040).

| Item | Title | Acceptance criteria (summary) | Status |
|---|---|---|---|
| OV-042 | Branch and worktree consolidation | Owner decides merge/keep/abandon for `task/OV-032-cloud-deployment`, `codex/kookoo-carrier-adapter`, `feat/conversation-naturalness`, `codex/brand-logo-preservation`, the stash and two `.codex` worktrees; nothing deleted without approval | Blocked on owner decisions |
| OV-039 | Railway productionisation | Owner provides account and plan; deployed behind HTTPS with `OMNI_PUBLIC_BASE_URL`, volume for SQLite, secrets set; smoke checks recorded | Blocked on owner |
| OV-040 | Real-phone acceptance (Vobiz) | Owner present with provider quota; one inbound and one outbound real call recorded as real-PSTN evidence | Blocked on owner |

The college schedule (Interim Review 1 by 18 Dec, Interim Review 2 11 to 22 Jan, report 5 Mar, Final Review 22 to 31 Mar) sets the real deadlines; the week-by-week plan is `PHASE2_BUILD_TIMELINE.md`, the paper plan is `docs/research/PAPER_PLAN.md`.

Needs from the owner before the iteration starts: the decisions in `docs/PHASE2_PRODUCT_CONTRACT.md` (language matrix, deploy target, appointment model, outbound dialing) and the audit retention default.


---
## Iteration 4 — closed 2026-12-06 (OV-042 carried over)
**Goal:** bring the docs and handoff back in line with the merged state, close the account-security gaps found in review, and clear the branch backlog, so the remaining Phase 2 work (OV-039 Railway, OV-040 live call) starts from a clean base.

| Item | Title | Acceptance criteria (summary) | Status |
|---|---|---|---|
| OV-050 | Self-service password change | A signed-in member can change their own password (current password required); other sessions revoked; audited; console control; tests | Done (merged, CI 47479559889) |
| OV-051 | Audit coverage for admin configuration | Tool registration, line add, knowledge add/delete and outbound dial requests recorded with actor; shown in Recent activity | Done (merged, CI 47480531797) |
| OV-043 | Reconcile docs | PROJECT_STATUS, DEPLOYMENT (Vobiz) and PRD scope match Phase 2; handoff docs 00-10 refreshed to the post-OV-051 state (re-refreshed after OV-053 in OV-054) | Done (merged, CI 47482490082) |
| OV-052 | Password policy and offline owner reset | Weak passwords refused when set (not at sign-in); owner can recover via `python -m omnivoice.reset_owner` on the server; audited; tests | Done (merged, CI 47526502012) |
| OV-053 | Audit follow-ups | Secret-URL views, dial outcome and correlation id recorded; knowledge-title retention decided and documented; tests | Done (merged, CI 47626349544) |
| OV-042 | Branch and worktree consolidation | Owner decides merge/abandon for each stale branch and worktree; nothing deleted without approval | Blocked on owner decisions |

Dependencies: none external. Risks: console JS is guarded by three browser checks only; OV-042 needs owner decisions that did not arrive this iteration.

### Demo
Evidence class: automated tests and local browser checks only (scripted/deterministic; no carrier, provider or real call). `main` CI green after each merge (last run 47626349544). Release gate 6/6 with 445 tests (417 at the start of the iteration). Any signed-in member can change their own password (current password required, other sessions signed out); weak passwords (common, repeated, sequential, containing the email) are refused when set; a forgotten owner password is recoverable on the server with `python -m omnivoice.reset_owner`. The owner's Recent activity now also records phone-line registration, tool registration, FAQ/document add and delete, carrier-secret views and outbound dial requests with their outcome and a correlation id. Not demonstrated: any real call, carrier or provider behaviour.

### Retro
- What went well: owner merge steps were given as separate single commands from the start (the Iteration 3 retro change) and every merge was confirmed against a new CI run id; each item shipped as branch, tests, gate, commit; the gate caught two real regressions (a pinned response shape, browser-check passwords the new policy refused).
- What slowed us: OV-042 and the Phase 2 product decisions stayed blocked on the owner, so the iteration could not touch OV-039/OV-040; independent reviews were skipped on OV-052, OV-053 and the docs tasks and should be restored; tests for OV-052 and OV-053 were partly written alongside code instead of strictly red-first.
- One change for next iteration: get the owner's decisions (branch fate, language matrix, deploy target, appointment model, outbound dialing, 365-day retention) at planning time, and run the `/code-review` pass before every merge.

---
## Iteration 3 — closed 2026-12-05
**Goal:** make role-based access usable from the console and close the OV-038 review follow-ups.

| Item | Title | Acceptance criteria (summary) | Status |
|---|---|---|---|
| OV-047 | Console Team panel and role-aware UI | Owner can list/add/edit/remove members in the console; read-only/operator controls hidden; `tests/browser_team_check.py` in the release gate | Done (merged, CI 47381782893) |
| OV-046 | Admin audit trail | User create/update/delete/password-reset recorded with actor and time; visible to the owner | Done (merged, CI 47387180038) |
| OV-048 | Auth hardening follow-ups | Atomic user changes with audit row; tool endpoint URL and `auth_env` hidden below admin; audit retention | Done (merged, CI 47477536639) |

Dependencies: none external. Risks: console JS has no unit tests; the browser check is the only guard, so it stays in gate 4.

### Demo
Evidence class: automated tests and a local browser check only (scripted/deterministic; no carrier, provider or real call). `main` CI green after each merge (last run 47477536639). Release gate 6/6 with 395 tests (380 at the start of the iteration). The owner signs in, opens Team, adds a read-only member for one enterprise, and that member then sees a restricted console (no Team, no admin controls, one enterprise); promoting to operator or admin changes the console on next sign-in, and removing the member blocks sign-in (`tests/browser_team_check.py`, 7 checks). Every member change and enterprise creation lands in the audit trail with actor and time, readable only by the owner (`tests/test_audit.py`). Not demonstrated: any real call, carrier or provider behaviour.

### Retro
- What went well: each item went branch, tests first, gate, independent review, docs, owner-approved merge, and CI confirmation. The independent reviews caught real defects before merge: role-gated controls missed in a second renderer (`operations.js`), a Team fetch that could blank the console, an audit write that was not atomic with its change, and a delete race that wrote duplicate audit rows.
- What slowed us: instructions had to be repeated for the Windows Command Prompt versus PowerShell differences (`;` chaining); console JS is only guarded by one browser check; two renderers exist for the same tables.
- One change for next iteration: give the owner merge steps as separate single commands from the start, and consolidate the duplicated knowledge/lines renderers so role gating lives in one place.

---
## Iteration 2 — closed 2026-12-03
**Goal:** make Phase 2 behaviour provable: record the product contract, prove the failure scenarios, and enforce roles.

| Item | Title | Acceptance criteria (summary) | Status |
|---|---|---|---|
| OV-036 | Phase 2 product contract in repo | `docs/PHASE2_PRODUCT_CONTRACT.md` committed with the owner decisions (Vobiz, four-tier roles) and the remaining open decisions | Done (merged to `main`) |
| OV-037 | Failure-scenario regression suite | Each of the six scenarios has a test asserting state transition, caller outcome and persisted audit result; gate green | Done (11 tests; scripted evidence; no production change) |
| OV-038 | RBAC | Roles enforced per the matrix; member provisioning; Origin/CSRF check on cookie writes; expired-session purge; independent review; gate green | Done (4 roles, member API, CSRF, purge; review fixed; follow-ups OV-046..048) |

Dependencies: OV-036 decisions (done); no carrier or provider spend is needed (tests are deterministic/scripted evidence only).
Risks: OV-038 touches auth paths used by the console and browser checks, so the browser gate must stay green; keep changes small and reviewable.

### Demo
Evidence class: automated tests only (scripted/deterministic; no carrier, provider or real call). `main` CI green after each merge (last run 47075148881). Release gate 6/6 with 380 tests (348 at start of the iteration): 11 failure-scenario tests (`tests/test_failure_scenarios.py`) and 21 RBAC/CSRF/session tests (`tests/test_rbac.py`). Members are managed through `/api/users`; there is no console screen for it yet (OV-047).

### Retro
- What went well: small branches merged one at a time with CI confirmation; an independent review of OV-038 caught two real issues (open event stream after revocation, Origin check behind proxies) before merge; mutation checks showed the new tests fail when the protected behaviour is removed.
- What slowed us: the same commands repeated by hand for every merge; a TestClient limitation made the streaming test awkward; one accidental `git add` of the untracked handoff ZIP (caught before commit).
- One change for next iteration: stage files by explicit path, never `git add -A` on a directory; keep each iteration to one user-visible increment (the console Team panel) alongside its follow-up fixes.

---
## Iteration 1 — closed 2026-12-03
**Goal:** put the existing Phase 2 progress on a safe, reviewed, releasable footing.

| Item | Title | Acceptance criteria (summary) | Status |
|---|---|---|---|
| OV-035 | Land and secure account auth + bookings | Release gate green; cookie `secure` flag driven by config; backlog/status docs updated; owner-approved commit on a task branch | **Done** (merged to local `main`; gate 6/6, 348 tests; review findings fixed or deferred to OV-038) |
| OV-041 | CI workflow | `ci.yml` passes on a pushed branch (ruff, pytest, landing build) | Done (CI green on `main`, run 47052515084) |
| OV-036 | Phase 2 product contract in repo | Contract and unresolved decisions committed under `docs/`; owner decisions recorded | Moved to Iteration 2 |

Dependencies: owner decisions in `docs/handoff/claude/08_OPEN_QUESTIONS_AND_BLOCKERS.md`; permission to push.
Risks: uncommitted auth work currently lives only in the working tree.

### Demo
_(to fill at end of iteration; name the evidence class)_

### Retro
- What went well:
- What slowed us:
- One change for next iteration:

---
## Template for a new iteration
```
## Iteration N — YYYY-MM-DD
**Goal:**
| Item | Title | Acceptance criteria | Status |
Dependencies / risks:
### Demo
### Retro
```
