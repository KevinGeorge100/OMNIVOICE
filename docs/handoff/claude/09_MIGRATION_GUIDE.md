# 09 — Migration Guide (to Claude Pro / Claude Code)

## What moves
- The Git repository (all local branches, the stash and worktrees are **local-only**: only `main` has an upstream). Back up the whole folder `C:\Projects\OMNIVOICE` including `.git` before any machine change, e.g. a zip or `git bundle create omnivoice.bundle --all` (read-only for the repo). Do not rely on GitHub: unmerged `codex/*` and `task/*` branches, the stash and any uncommitted work are not there.
- Untracked `report_assets/` (and this handoff ZIP). Everything else is committed and pushed (`main` = `origin/main`).
- This handoff package (`docs/handoff/claude/`, root `CLAUDE.md`).

## What does NOT move (recreate by the user)
`.env` and API keys (Sarvam, Gnani, Groq, Langfuse, Vobiz, Exotel, Twilio), `data/omnivoice.db`, `models/` (re-run `omnivoice models`), `.venv` (recreate from `requirements.lock`), `logs/`, `artifacts/`, git-ignored personal documents, any copilot/Antigravity session history, carrier-portal configuration and Cloudflare tunnel state.

## Checklist
1. Back up repo (above). Do **not** run `git clean`, `reset`, `checkout .` or branch deletion.
2. Open the repo in Claude Code at `C:\Projects\OMNIVOICE`; confirm `CLAUDE.md` loads.
3. Recreate `.venv`, install `-c requirements.lock -e .[dev,semantic,mcp]` (user confirms), run `pytest` (expect 340 pass on the current tree) and `ruff`.
4. Restore `.env` from the user's secret store (never paste into chat).
5. Account auth/bookings are already merged (OV-035); start new work on a `task/OV-XXX` branch off `main` per `docs/process/ENGINEERING_PROCESS.md`.
6. Update `docs/PROJECT_STATUS.md` and `docs/BACKLOG.md` after each completed milestone.
7. Paste `10_FIRST_SESSION_PROMPT.md` as the first message.

## Mapping from the old workflow
| Old (Antigravity/Copilot) | Claude Code |
|---|---|
| `.agents/rules/*.md`, `.agents/skills/*/SKILL.md` | Kept in place; `CLAUDE.md` points to them. Skills are not auto-registered as Claude Code skills; read them manually or ask the user to install them under `.claude/skills/`. |
| Completion report (10 sections) | Keep producing it at task end (`.agents/rules/task_execution.md`). |
| Human approval before commit | Unchanged. |
| Release gate `verify-dod.ps1` | Unchanged; run before declaring done. |
| Session plan in `~/.copilot/session-state/.../plan.md` | Captured in doc 02; consider committing a repo copy of the contract after the user approves. |

## Risks
Stale status docs; Windows-only scripts; unpushed local-only branches; evidence-class confusion; spending provider/carrier quota by running live scripts.
