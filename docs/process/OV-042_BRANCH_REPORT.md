# OV-042 branch and worktree report (2026-12-07)

Read-only inspection of `main` (at the OV-054 merge) against the four unmerged branches. Nothing was changed, merged or deleted. Each row ends with a recommendation; the owner decides.

Method: `git cherry main <branch>` (is the patch already on `main`), `git merge-tree` (would it merge cleanly), `git diff --stat` against the merge base. Behavioural claims are UNKNOWN unless a test or real call shows them; none was run for these branches.

## Unmerged branches

| Branch | What it adds | On main already? | Merge with main | Recommendation |
|---|---|---|---|---|
| `task/OV-032-cloud-deployment` (1 commit, 2026-10-17) | Railway validation prep: `Dockerfile`, `omnivoice/cli.py`, `tests/test_deployment.py`, deployment docs and research note | No | Conflicts in `docs/BACKLOG.md`, `docs/DEPLOYMENT.md`, `omnivoice/cli.py` | **Keep.** It is the starting point for OV-039 (Railway). Rebase or cherry-pick it as the first step of that task rather than merging now. |
| `codex/kookoo-carrier-adapter` (1 commit, 2026-10-22) | KooKoo/Ozonetel inbound carrier adapter, rehearsal script, `tests/test_kookoo.py` | No | Conflicts in 7 files (`app.py`, `models.py`, `session.py`, `transport.py`, `app.js`, `index.html`, `tests/browser_check.py`) | **Owner call.** Vobiz is the verified carrier. If KooKoo is not planned, tag the tip (`git tag archive/kookoo-carrier-adapter <branch>`) and abandon; if it is, it needs a fresh port onto the current `app.py`. |
| `feat/conversation-naturalness` (1 commit, 2026-10-26) | Phone-dialogue and spoken-phrasing refinements in `dialogue.py`, `speech.py`, `session.py` plus test updates | No | Merges cleanly as text | **Evaluate, do not merge blind.** It changes caller-facing behaviour, so it needs the full test run on the merge result and a real-call check (OV-040) before it counts as an improvement. A throwaway task branch can run the tests first. |
| `codex/brand-logo-preservation` (6 commits, 2026-10-22/23) | 3 commits are already on `main` as equivalent patches (Vobiz adapter, number registration, URL preflight). 3 are not: OmniVoice logo across console and landing, responsive connection UX, token onboarding on the locked screen | Partly (3 of 6) | Conflicts in 7 files (`VOBIZ.md`, `app.py`, `app.js`, `index.html`, `operations.js`, `tests/browser_check.py`, `tests/test_vobiz.py`) | **Port, then abandon.** Take the logo assets and `landing/` changes as a new small task (landing files do not conflict), redo the console edits against the current console, then retire the branch. Light theme stays the default. |

## Other branches

- Already merged into `main` (safe to delete once approved): `task/OV-043`, `OV-046` to `OV-054`, `codex/final-demo-booking`, `codex/final-demo-launcher`, `codex/final-demo-readiness`, `codex/vobiz-carrier-clean`, `codex/vobiz-live-ingress-backpressure`.
- Not inspected here: `task/OV-023-voice-continuity`, `task/OV-024-natural-dialogue`, `codex/vobiz-carrier-adapter` (carries the stash below).
- Stash `stash@{0}` ("park prior console brand palette before Vobiz finalization") relates to the brand work; keep until the brand port is decided.
- Worktrees: `C:/Users/Asus/.codex/worktrees/final-demo-readiness/OMNIVOICE` (`codex/vobiz-carrier-clean`, merged) and `.../kookoo-carrier-adapter/OMNIVOICE` (`codex/kookoo-carrier-adapter`, unmerged). Removing a worktree discards uncommitted files in it, so check each with `git -C <path> status` first.

## Decisions needed from the owner

1. OV-032: keep for OV-039? (recommended yes)
2. KooKoo: wanted at all? (tag and abandon, or plan a port)
3. Conversation naturalness: run an evaluation branch? (recommended yes, after which a real call decides)
4. Brand/logo: port the three unmerged commits as a new task? **Owner chose the port on 2026-12-07; only the logo commit was ported (OV-055). The two console UX commits were left on the branch.**
5. Delete the merged local branches listed above? (safe; only on explicit approval)
