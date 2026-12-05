# 10 — First Session Prompt (paste into Claude Code)

```text
You are taking over the OmniVoice engineering project in C:\Projects\OMNIVOICE.

Step 1 — orient (read-only):
- Read CLAUDE.md, then docs/handoff/claude/00_READ_ME_FIRST.md through 09_MIGRATION_GUIDE.md.
- Run: git status, git branch -vv, git log --oneline -10, git stash list, git worktree list.
- Compare with docs/handoff/claude/01_CURRENT_STATE.md and tell me about any differences.

Step 2 — do NOT change anything yet. Report:
- Whether main matches origin/main and the tree is clean apart from the untracked report_assets/ (and handoff ZIP).
- Whether pytest (.venv) still reports 417 passed (2026-12-05), ruff is clean, and the latest GitHub CI run on main is green.
- Which docs are still stale per doc 08 (docs/PROJECT_STATUS.md, docs/BACKLOG.md, other handoff docs).

Step 3 — ask me to decide, one at a time, in this order:
1. The unresolved Phase 2 product decisions in docs/handoff/claude/02_PHASE2_PRODUCT_CONTRACT.md.
2. The first small, independently verifiable Phase 2 task (default proposal: whichever Iteration 4 item is next in docs/process/ITERATION_PLAN.md; OV-039/OV-040 need the owner) and the iteration scope in docs/process/ITERATION_PLAN.md.
3. Follow docs/process/ENGINEERING_PROCESS.md: task branch, release gate, independent review, my approval before merge or push.

Rules: never invent test results or capabilities; keep evidence classes separate; never print secrets or caller data; no commit/push/branch change without my explicit approval; no scope expansion — propose new OV-XXX items instead.
```
