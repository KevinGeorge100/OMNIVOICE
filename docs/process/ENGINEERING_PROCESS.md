# OmniVoice — Engineering Process

Status: **adopted 2026-12-03 (proposal approved by the project owner); first used on the next iteration.** Adapts ideas from Meta's published release practice ("Rapid release at massive scale", Engineering at Meta, 2017) to a small team. It extends, and does not replace, `.agents/rules/*`, `docs/DEFINITION_OF_DONE.md` and `docs/BACKLOG.md`.

## Principles
1. **One releasable mainline.** `main` always passes the release gate. Everything else is short-lived.
2. **Small changes, merged often.** One logical change per branch; target 1–3 days from branch to merge. Long-lived `codex/*` style branches are an anti-pattern.
3. **Automate the checks, keep a human on the merge.** CI layers mirror Meta's build → static analysis → tests; the owner approves every merge and every push.
4. **Ship dark, then widen.** New behaviour lands behind an `OMNI_*` flag or on a synthetic tenant first; rollout is staged (below).
5. **Evidence over assertion.** No capability claim without an executable check and an evidence class (see `docs/research/FINAL_METRICS_REGISTRY.md`).
6. **Learn from failures.** Any failed live call or wrong booking gets a blameless write-up.

## Work tracking
- Source of truth: `docs/BACKLOG.md` (`OV-XXX`). Each item needs: goal, acceptance criteria, non-goals, evidence class, dependencies.
- GitHub Issues may mirror items (use `.github/ISSUE_TEMPLATE/ov-item.md`) but the file wins on conflict.
- Current iteration: `docs/process/ITERATION_PLAN.md` (1–3 items, 1 week).

## Cadence (1-week iterations)
| Moment | What | Output |
|---|---|---|
| Plan (start) | Pick 1–3 `Planned` OV items; confirm dependencies and acceptance criteria | `ITERATION_PLAN.md` updated |
| Daily | Update item status; keep the working tree clean at end of day | status in plan file |
| Demo (end) | Show the working behaviour, with the evidence class named | notes in plan file |
| Retro (end) | What slowed us, what to change, one action | retro section in plan file |
| Half-year plan | Re-read `02_PHASE2_PRODUCT_CONTRACT.md`; reorder backlog | updated Phase 2 section |

## Branching and merging
- Branch from an up-to-date, clean `main`: `task/OV-XXX-short-name`. Never work on `main`.
- Commit messages: `type(scope): summary` (existing style), body states the OV item.
- Commits are made only with explicit owner approval. Merge by fast-forward or squash; delete the task branch afterwards.
- Before a branch is created, uncommitted work on the current branch must be committed or consciously carried over by the owner. Never discard it.

## Quality layers (definition of "green")
| Layer | Local | CI (`.github/workflows/ci.yml`) |
|---|---|---|
| Static analysis | `ruff check omnivoice tests` | yes |
| Unit/API/streaming tests | `pytest tests/` | yes |
| Landing build | `npm run build` in `landing/` | yes |
| Browser E2E | `tests/browser_check.py` | not yet (manual) |
| Hygiene and whitespace | gates 5 and 6 of `scripts/verify-dod.ps1` | not yet (manual) |
`scripts/verify-dod.ps1` remains the authoritative local gate. CI is a safety net and is **unverified until its first run on GitHub**.

## Review
- Every change gets an independent review before merge (a human, or an agent reviewer such as `/code-review`), then owner approval.
- Review checklist: acceptance criteria met; tests exercise the invariant; no secrets or caller data; confirmation-gated writes and tenant isolation intact; docs/status updated.
- Findings are triaged: fix now / new backlog item / not applicable.

## Rollout stages (feature flags + staging)
1. Local with synthetic tenant (`demo.ps1`, deterministic tests).
2. Staging service (Railway, after OV-039) with synthetic tenant and a test number.
3. One real tenant, one carrier line, flag enabled for that tenant only.
4. General availability. At each stage record an evidence class, and keep a kill switch (flag off or `OMNI_ENABLE_OUTBOUND=false`) ready.

## Incidents
Failed live call, wrong or duplicate booking, leaked data, or outage: file `docs/process/incidents/YYYY-MM-DD-title.md` from `INCIDENT_TEMPLATE.md` within 48 hours. Blameless; ends with at least one backlog item or a stated reason for none. Never include raw transcripts, phone numbers or credentials.

## Metrics (tracked per iteration, not as targets)
Lead time per OV item; CI pass rate on `main`; escaped defects (incidents); count of claims with evidence vs without; for live calls: completed calls, bookings confirmed, errors — each labelled with its evidence class.

## Definition of done (summary)
Acceptance criteria met and demonstrated; tests added and green (exact counts recorded); release gate run; review triaged; `PROJECT_STATUS.md`, `BACKLOG.md` and affected `docs/handoff/claude/` files updated; completion report per `.agents/rules/task_execution.md`; owner approval recorded.
