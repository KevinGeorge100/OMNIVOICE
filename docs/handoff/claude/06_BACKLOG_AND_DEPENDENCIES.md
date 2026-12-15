# 06 — Backlog and Dependencies

Canonical tracker: `docs/BACKLOG.md` (IDs `OV-XXX`; status key Planned/In Progress/Deferred/Blocked/Done). It now carries Phase 2, clinic, research, and client-onboarding items through **OV-093**, and `docs/DEPLOYMENT_PLAN.md` defines `D0`–`D8` for `OV-039`. The mapping table below is the original 2026-12-02 snapshot and is kept for history — `docs/BACKLOG.md` and `docs/process/ITERATION_PLAN.md` are authoritative.

## Backlog state per docs/BACKLOG.md (as read 2026-12-02)
- Done: OV-001–006, 009, 010, 011A, 011B, 021–026, 028(A–D), 029, 030, 031, 033, 034 (033/034 text says "pending review and merge"; see discrepancies).
- Deferred: OV-027 and OV-032 (Railway; no service deployed).
- Planned: OV-007 acoustic barge-in rehearsal; OV-008 real multilingual turn verification; OV-011 Alembic; OV-012 Postgres; OV-013 Redis; OV-014 metering; OV-015 billing; OV-016 production container deployment; OV-017 OpenTelemetry; OV-018 SDKs; OV-019 granular RBAC; OV-020 harden Exotel stream auth.

## Suggested Phase 2 (product) work breakdown (proposed, not approved)
| Step | Candidate work | Depends on | Existing OV |
|---|---|---|---|
| P2-1 | Write the contract into repo docs (supported carrier, languages, claims, non-goals, metrics); reconcile PRD | user decisions in doc 08 | — |
| P2-2a | Commit/review the auth + bookings work | user approval | DONE: merged as OV-035 |
| P2-2b | Map six failure scenarios to tests; add missing ones with persisted audit | existing actions/sales | OV-011B |
| P2-2c | Qualification step definition (fields captured on lead) | product decision | — |
| P2-2d | Real-phone acceptance journey run with evidence capture | carrier path, provider keys, tunnel/host | OV-031 L-C |
| P2-3a | RBAC: roles, member provisioning, secure cookie, login throttling, audit trail | P2-2a | DONE: OV-038, OV-046..OV-051 (password policy and owner recovery: OV-052) |
| P2-3b | Console completeness (tenant onboarding, diagnostics, empty/error states) | — | OV-026/034 |
| P2-4 | Railway: config, volume checks, PORT (static audit PASS; deployment verification pending), secrets, SQLite backup, rollback, WSS/SSE checks, restart behaviour | Railway account/plan; P2-3a | OV-027/032/016 |
| P2-5 | Showcase packaging + claims reconciliation (landing, README) | P2-2d, P2-4 | OV-004-style |
| Later | Alembic/Postgres, Redis, billing, CRM/calendar, SDKs | explicit promotion | OV-011–015, 018 |

## Cross-cutting dependencies
- External accounts: Vobiz (credentials, number, CDR), Sarvam, Groq (rate limits hit in OV-030), Gnani, Railway, Cloudflare quick tunnel (temporary). Credentials are not in this package.
- Branches not in main that carry relevant work: `task/OV-032-cloud-deployment` (Railway prep), `codex/kookoo-carrier-adapter`, `feat/conversation-naturalness`, `codex/brand-logo-preservation`. Decide to merge/cherry-pick/abandon — do not delete.
- Windows-centric tooling (`*.ps1`, `verify-dod.ps1`); Railway/Linux parity untested.
