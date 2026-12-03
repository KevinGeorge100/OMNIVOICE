# Iteration Plan

Process: `ENGINEERING_PROCESS.md`. One section per iteration, newest first. Statuses: Planned / In Progress / Blocked / Done.

## Iteration 2 — started 2026-12-03 (owner-approved scope)
**Goal:** make Phase 2 behaviour provable: record the product contract, prove the failure scenarios, and enforce roles.

| Item | Title | Acceptance criteria (summary) | Status |
|---|---|---|---|
| OV-036 | Phase 2 product contract in repo | `docs/PHASE2_PRODUCT_CONTRACT.md` committed with the owner decisions (Vobiz, four-tier roles) and the remaining open decisions | In progress |
| OV-037 | Failure-scenario regression suite | Each of the six scenarios has a test asserting state transition, caller outcome and persisted audit result; gate green | Done (11 tests; scripted evidence; no production change) |
| OV-038 | RBAC | Roles enforced per the matrix; member provisioning; Origin/CSRF check on cookie writes; expired-session purge; independent review; gate green | Done (4 roles, member API, CSRF, purge; review fixed; follow-ups OV-046..048) |

Dependencies: OV-036 decisions (done); no carrier or provider spend is needed (tests are deterministic/scripted evidence only).
Risks: OV-038 touches auth paths used by the console and browser checks, so the browser gate must stay green; keep changes small and reviewable.

### Demo
_(to fill at end of iteration; name the evidence class)_

### Retro
- What went well:
- What slowed us:
- One change for next iteration:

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
