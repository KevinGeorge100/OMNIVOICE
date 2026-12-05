# 02 — Phase 2 Product Contract

Source of intent: user-approved direction supplied with the handoff request, matching `C:\Users\Asus\.copilot\session-state\a0e7db92-bfe5-4eca-9837-d7d8bd72ac1a\plan.md` (accessible; read in full; file timestamp "Nov 24 16:17" as listed by the OS, i.e. most likely 2026-11-24). **That plan lives outside the repository and is not committed.** `docs/PRD.md` (v1.5, 2026-10-04) still describes a broader "enterprise Voice AI telephony infrastructure platform", so PRD ↔ Phase 2 niche is **not reconciled** (UNKNOWN whether PRD should be rewritten).

Naming collision: `docs/ROADMAP.md` already has "PHASE 2 — Reliability & Provider Resilience" (older numbering; OV-009/010 delivered it locally). The Phase 2 below is the *new* product phase. Always say "Phase 2 (product)" to avoid confusion.

## Product intent (not implementation)
Inbound voice receptionist for Indian service businesses that miss high-intent phone leads: answer approved business questions, qualify callers, offer valid appointment slots, confirm bookings safely.

Launch target: deployable single-worker Railway MVP with durable storage, one verified carrier path, outbound dialing, grounded knowledge, explicitly confirmed actions, an evidence-backed language matrix, RBAC and a polished Operations Console.

Release scope extras in plan.md: organisation roles (owner/admin/operator/read-only), observability, backups, health/readiness, rollback, runbook, showcase with labelled limitations.

Boundaries: multi-worker, billing/subscriptions, external CRM/calendar are deferred unless explicitly promoted. No carrier/language/latency/production-readiness claim without direct evidence. Exotel/Vobiz are the primary verification scope; other adapters stay "compatibility status" until validated.

## Acceptance journey (plan.md, non-negotiable)
Real call → approved FAQ answered → requirement qualified → availability checked, only valid slots offered → explicit caller confirmation → exactly one booking → Console shows call, booking, action status, audit timeline. Must be repeatable with documented setup, resettable fixture, carrier preflight and evidence capture; real-call evidence kept separate from deterministic/loopback evidence.

Failure scenarios requiring state transition + caller outcome + persisted audit + regression test: no/stale slots; ambiguous confirmation; duplicate confirmation; provider timeout; caller interruption; disconnected call.

## Status per Phase 2 step (implementation reality)
| # | Step | Status | Evidence / gap |
|---|---|---|---|
| 1 | Freeze product contract | **PARTIALLY IMPLEMENTED** (intent only) | Plan exists outside repo; not in `docs/`; supported carrier/language/metrics matrix not written down; PRD unreconciled. This handoff captures the contract but does not "freeze" it. |
| 2 | Core workflow | **PARTIALLY IMPLEMENTED** | `omnivoice/sales.py` tools `lookup_lead`, `check_demo_slots`, `schedule_demo`, `create_followup`; `actions.py` states `staged→armed→executing→committed|failed|unknown|cancelled`; unique-slot constraint and conditional booking; `demo_booking.py` grounding for synthetic demo tenant; bookings API (uncommitted). Failure scenarios: scripted evidence for stale-slot/duplicate/ambiguity exists in OV-011B/OV-031 (25 and 12 scenarios) but a one-to-one mapping to the six required scenarios + persisted audit was **not verified** in this handoff → UNKNOWN. Qualification step is not a distinct implemented component (UNKNOWN; handled by LLM prompt/tools). No real-PSTN booking evidence found. |
| 3 | Administration and RBAC | **IMPLEMENTED (scripted/local evidence)** | Owner/admin/operator/read-only enforced per tenant (OV-038), member API and console Team page (OV-047), audit trail (OV-046/048/051), self-service password change (OV-050), CSRF and session purge. Not proven in production; password policy and owner recovery open (OV-052). |
| 4 | Railway productionisation | **PLANNED / BLOCKED** | `Dockerfile`, `compose.yaml`, `docs/DEPLOYMENT.md` exist; OV-032 prep on unmerged `task/OV-032-cloud-deployment` (@9fe8240); no Railway service ever deployed; account/plan readiness cited as the blocker. No migrations/backup tooling (OV-011 Alembic planned). |
| 5 | Showcase | **PARTIALLY IMPLEMENTED** | `demo.ps1`, `scripts/seed_demo.py`, `reset_demo.py`, `rehearse_final_demo_booking.py`, `docs/FINAL_DEMO_*.md`, Vobiz preflight. Local demo exists; a documented *real-phone* end-to-end booking journey with captured evidence: **UNKNOWN / not found**. |

## Unresolved product decisions (preserved, not decided)
- Which single carrier is "the verified path": DECIDED 2026-12-03, Vobiz (`docs/PHASE2_PRODUCT_CONTRACT.md`).
- Evidence-backed language matrix: which locales, and what evidence suffices. Code accepts 11 locales (interface support only).
- Role model: DECIDED 2026-12-03, four tiers; matrix in `docs/PHASE2_PRODUCT_CONTRACT.md` and enforced by OV-038.
- Whether DEPLOY target stays Railway (Singapore region recommended in docs; Mumbai Fly.io alternative) given India latency.
- Appointment/"demo" semantics: current code books *demo slots for leads*; whether a service-business appointment model (service type, staff, duration) is required: UNKNOWN.
- Whether outbound dialing is in the launch gate (flag `OMNI_ENABLE_OUTBOUND`, Vobiz outbound unverified).
