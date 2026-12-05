# 04 — Technical Decisions (already made; change only with user approval)

Sources: `docs/adr/ADR-001`, `docs/ARCHITECTURE.md`, `docs/DEPLOYMENT.md`, `docs/PROJECT_STATUS.md`, `.agents/rules/*`, code. "Decision date" is only given where a document states it.

| # | Decision | Rationale (as documented) | Consequence |
|---|---|---|---|
| D1 | Single-worker asyncio process | Active sessions, history, FAISS and SQLite concurrency live in process memory | No horizontal scaling; restart drops calls; Redis/distributed registry deferred (OV-013) |
| D2 | SQLite (WAL, FK on) on a durable volume | Simplicity for MVP | Single global `asyncio.Lock` in `store.py` (known contention); no migrations; Postgres/Alembic deferred (OV-011/012) |
| D3 | Sarvam default, Gnani optional for STT/TTS; Groq for LLM | Indian-language coverage; latency | Provider outages bounded by `resilience.py`; no provider claims beyond tested paths |
| D4 | Local Silero ONNX VAD + FlexDuo interruption (ADR-001, 2026-09-21) | Fix turn-taking thrash seen in OV-005 call #2 | Bounded 750 ms continuation coalescing; backchannel suppression; do not revert without re-validation |
| D5 | Writes only through `ActionEngine` with exact-phrase confirmation armed after playback | Safety: no unconfirmed side effects | LLM can only *stage*; interruption/disconnect cancels; ambiguous results become `unknown` and stay reconcilable |
| D6 | Tools are tenant-scoped; HTTPS tool URLs are admin-owned with SSRF guards; MCP optional/off by default | Prevent model-chosen destinations | New integrations go through the registry |
| D7 | No audio recording persisted | Privacy | Evidence relies on telemetry/CDRs, not recordings |
| D8 | Evidence-class discipline (PSTN vs gateway vs loopback vs synthetic) | Research honesty (OV-033) | Every claim must cite its class; see doc 05 |
| D9 | White/light theme default; dark opt-in stored in `localStorage["omni-theme"]` | `.agents/rules/theme_preference.md` | Applies to console and landing |
| D10 | Personal/strategy docs are git-ignored (see `.gitignore`: vision, persona, budget, review, live-test-setup, original proposal) | `.agents/rules/git_hygiene.md` | Those files exist locally only and were deliberately **excluded** from this package |
| D11 | Workflow: backlog ID → task branch off clean `main` → plan → implement → tests → `scripts/verify-dod.ps1` → CodeRabbit (`cr review --uncommitted`) → triage → completion report → **human approval** → commit → ff-merge → push → delete branch | `.agents/rules/development_workflow.md` | Strict no-scope-expansion rule; discoveries become proposed OV items |
| D12 | Vobiz is the current carrier path (µ-law 8 kHz); demo uses Cloudflare Quick Tunnel | Exotel trial credit exhausted | Quick tunnel is temporary; not a production ingress |
| D13 | Railway (Singapore) recommended primary cloud; Fly.io Mumbai alternative | `docs/DEPLOYMENT.md` | Not validated; see blockers |
| D14 | Account auth via HttpOnly session cookie + owner bootstrap (merged in OV-035; role model and member management decided 2026-12-03 under OV-036/OV-038) | Replace paste-the-token console login | `Secure` flag configurable (OV-035); member provisioning, four-tier roles, login throttling and CSRF done (OV-038); password policy and owner recovery remain (OV-052) |

## Conflicts between the rules and Claude Code usage
- `.agents/rules/*` address "Antigravity" and mention a CodeRabbit CLI; Claude Code should follow the *spirit* (backlog trace, no scope creep, human approval before commit, completion report) and use whatever reviewer the user prefers. Whether CodeRabbit is still available: UNKNOWN.
- The workflow says never work on `main`, branch from clean `main`. Expected untracked items are only `report_assets/` and the handoff ZIP; anything else dirty needs the owner's decision (see doc 09).
