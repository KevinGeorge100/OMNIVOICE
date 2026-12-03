# OmniVoice — instructions for Claude Code

OmniVoice is a single-worker Python 3.11 (FastAPI) voice-receptionist backend with an operations console (`omnivoice/`), a Next.js landing site (`landing/`) and research/evidence docs (`docs/`).

## Before you do anything
1. Read `docs/handoff/claude/00_READ_ME_FIRST.md` and the rest of `docs/handoff/claude/` before implementation work. They record verified state, Phase 2 intent and blockers.
2. Existing project rules live in `.agents/rules/*.md` and `.agents/skills/*/SKILL.md` (there is no root `AGENTS.md`). Follow them; `landing/AGENTS.md` governs `landing/`. They are written for another agent ("Antigravity") — apply their intent: backlog traceability (`docs/BACKLOG.md`), task branches, no scope expansion, completion report, human approval.
3. Run `git status` and `git branch --show-current` at the start of every task. The tree may contain uncommitted user work and an untracked `report_assets/`: **preserve it**. Never run `git reset`, `clean`, `checkout .`, `stash drop`, rebase or branch deletion unless the user explicitly asks.

## Process
Work follows `docs/process/ENGINEERING_PROCESS.md` (1-week iterations, `task/OV-XXX` short-lived branches off `main`, layered checks, review before merge, owner approval for every commit/push/merge). Current iteration: `docs/process/ITERATION_PLAN.md`. Incidents: `docs/process/INCIDENT_TEMPLATE.md`.

## Working rules
- Never invent test results, metrics or capabilities. Quote command output. Mark unknowns as UNKNOWN.
- Keep evidence classes separate (real PSTN / live gateway / live-provider loopback / synthetic / scripted). See `docs/research/FINAL_METRICS_REGISTRY.md`. No carrier, language, latency or production-readiness claim without direct evidence.
- Prefer small, independently verifiable tasks. Use the validation commands in `docs/handoff/claude/07_SETUP_AND_RUNBOOK.md` (pytest, ruff, `tests/browser_check.py`, `scripts/verify-dod.ps1`) and report exact counts.
- Writes by the voice agent go only through `ActionEngine` with explicit confirmation; do not weaken that lifecycle.
- Never expose secrets or caller data: do not read, print or commit `.env`, API keys, tokens, carrier stream URLs, `data/*.db`, `logs/`, transcripts or call recordings. Do not place personal data in URLs or external requests.
- Live scripts that call providers or carriers cost money/quota and place real calls: ask first.
- Ask before changing architecture, scope, dependencies, or irreversible state (commit, push, merge, deploy, delete, schema changes). Do not commit without explicit approval.
- Light/white theme is the default for the console and landing page (`.agents/rules/theme_preference.md`).
- After a completed milestone, update `docs/PROJECT_STATUS.md`, `docs/BACKLOG.md` and the affected `docs/handoff/claude/` files (they are currently stale in places; see handoff doc 08).
