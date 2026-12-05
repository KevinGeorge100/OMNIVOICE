# Iteration Plan

Process: `ENGINEERING_PROCESS.md`. One section per iteration, newest first. Statuses: Planned / In Progress / Blocked / Done.

## Iteration 3 — started 2026-12-03 (proposed by Claude; owner said to proceed with Phase 2)
**Goal:** make role-based access usable from the console and close the OV-038 review follow-ups.

| Item | Title | Acceptance criteria (summary) | Status |
|---|---|---|---|
| OV-047 | Console Team panel and role-aware UI | Owner can list/add/edit/remove members in the console; read-only/operator controls hidden; `tests/browser_team_check.py` in the release gate | Done (merged, CI 47381782893) |
| OV-046 | Admin audit trail | User create/update/delete/password-reset recorded with actor and time; visible to the owner | Done on branch (awaiting merge) |
| OV-048 | Auth hardening follow-ups | Transactional user update/delete; connector config redacted below admin; audit retention | Done on branch (awaiting merge) |

Dependencies: none external. Risks: console JS has no unit tests; the browser check is the only guard, so keep it in gate 4.

### Demo
_(to fill at end of iteration; name the evidence class)_

### Retro
- What went well:
- What slowed us:
- One change for next iteration:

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
