# Phase 2 (product) contract

Status: committed 2026-12-03 (OV-036). Source of intent: owner-approved direction recorded in `docs/handoff/claude/02_PHASE2_PRODUCT_CONTRACT.md`. "Phase 2 (product)" is distinct from the older "PHASE 2 — Reliability" in `docs/ROADMAP.md`.

## Product intent
Inbound voice receptionist for Indian service businesses that miss high-intent phone leads: answer approved business questions, qualify callers, offer only valid appointment slots, confirm bookings safely.

Launch target: deployable single-worker Railway MVP with durable storage, one verified carrier path, grounded knowledge, explicitly confirmed actions, RBAC and a polished Operations Console.

Out of scope unless explicitly promoted: multi-worker, billing/subscriptions, external CRM/calendar.

## Acceptance journey (non-negotiable)
Real call -> approved FAQ answered -> requirement qualified -> availability checked, only valid slots offered -> explicit caller confirmation -> exactly one booking -> Console shows call, booking, action status and audit timeline. Real-call evidence is kept separate from deterministic/loopback evidence (`docs/research/FINAL_METRICS_REGISTRY.md`).

Failure scenarios that each need a state transition, a caller outcome, a persisted audit result and a regression test (OV-037): no/stale slot; ambiguous confirmation; duplicate confirmation; provider timeout; caller interruption; disconnected call.

## Decisions (recorded 2026-12-03 by the owner)
| Decision | Outcome |
|---|---|
| Verified carrier path | **Vobiz** (one real controlled call on 2026-10-26; Exotel trial credit is exhausted). Exotel stays "historical evidence"; other adapters stay "compatibility status" until validated. |
| Role model | **Four tiers**: owner, admin, operator, read-only (matrix below). |
| Language matrix | Still open. The code accepts 11 locales (interface support only); no language claim without direct evidence. |
| Deploy target | Still open (Railway vs Fly.io Mumbai); blocked on account/plan (OV-039). |
| Appointment model | Still open: current code books demo slots for leads; whether service type/staff/duration is needed is undecided. |
| Outbound dialing in launch gate | Still open (`OMNI_ENABLE_OUTBOUND`; Vobiz outbound unverified). |

## Role matrix (target for OV-038)
| Capability | owner | admin | operator | read-only |
|---|---|---|---|---|
| View calls, bookings, analytics, actions | yes | yes | yes | yes |
| Console confirm/cancel of staged actions | not offered | not offered | not offered | not offered |
| Add leads and demo slots | yes | yes | yes | no |
| Manage knowledge, lines, tools, agent settings; place outbound calls; view carrier connection details | yes | yes | no | no |
| Create/disable tenants and API tokens | yes | yes | no | no |
| Manage members and roles | yes | no | no | no |

Enforced by OV-038 in `omnivoice/app.py` (per-tenant minimum role) and covered by `tests/test_rbac.py`. Write confirmation is done by the caller on the call, so there is no console action endpoint to restrict. Server-wide bearer admin token (`OMNI_ADMIN_TOKEN`) keeps full access.

## Phase 2 items
OV-035 (done) account auth + bookings; OV-036 this contract; OV-037 failure-scenario regression suite; OV-038 RBAC; OV-039 Railway productionisation (blocked); OV-040 real-phone acceptance; OV-042 branch consolidation; OV-043 docs reconciliation. Tracking: `docs/BACKLOG.md`, iteration scope: `docs/process/ITERATION_PLAN.md`.
