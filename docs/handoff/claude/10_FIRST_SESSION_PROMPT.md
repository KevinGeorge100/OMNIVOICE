# 10 — First Session Prompt (paste into Claude Code)

```text
You are taking over the OmniVoice engineering project in C:\Projects\OMNIVOICE.

Step 1 — orient (read-only):
- Read CLAUDE.md, then docs/handoff/claude/00_READ_ME_FIRST.md through 09_MIGRATION_GUIDE.md.
- Run: git status, git branch -vv, git log --oneline -10, git stash list, git worktree list.
- Compare with docs/handoff/claude/01_CURRENT_STATE.md and tell me about any differences.

Step 2 — do NOT change anything yet. Report:
- Whether the uncommitted account-auth + bookings changes are still present and unchanged.
- Whether pytest (.venv) still reports 340 passed and ruff is clean.
- Which docs are stale (docs/PROJECT_STATUS.md, docs/BACKLOG.md) per doc 08.

Step 3 — ask me to decide, one at a time, in this order:
1. How to land the uncommitted work (commit on the current branch, new task branch, or leave).
2. The unresolved Phase 2 product decisions in docs/handoff/claude/02_PHASE2_PRODUCT_CONTRACT.md.
3. The first small, independently verifiable Phase 2 task to start.

Rules: never invent test results or capabilities; keep evidence classes separate; never print secrets or caller data; no commit/push/branch change without my explicit approval; no scope expansion — propose new OV-XXX items instead.
```
