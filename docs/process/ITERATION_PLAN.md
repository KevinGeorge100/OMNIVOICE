# Iteration Plan

Process: `ENGINEERING_PROCESS.md`. One section per iteration, newest first. Statuses: Planned / In Progress / Blocked / Done.

## Iteration 1 — proposed (week of 2026-12-07; awaiting owner confirmation)
**Goal:** put the existing Phase 2 progress on a safe, reviewed, releasable footing.

| Item | Title | Acceptance criteria (summary) | Status |
|---|---|---|---|
| OV-035 | Land and secure account auth + bookings | Release gate green; cookie `secure` flag driven by config; backlog/status docs updated; owner-approved commit on a task branch | **Done** (merged to local `main`; gate 6/6, 348 tests; review findings fixed or deferred to OV-038) |
| OV-041 | CI workflow | `ci.yml` passes on a pushed branch (ruff, pytest, landing build) | Done (CI green on `main`, run 47052515084) |
| OV-036 | Phase 2 product contract in repo | Contract and unresolved decisions committed under `docs/`; owner decisions recorded | Planned |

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
