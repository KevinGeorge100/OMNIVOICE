# OmniVoice — Engineering Backlog

**Document Status:** Canonical backlog tracker  
**Status Key:** `Planned` | `In Progress` | `Deferred` | `Blocked` | `Done`
**Priority Key:** `P0` (Critical) | `P1` (High) | `P2` (Medium) | `P3` (Low)  

---

## Backlog Index

| ID | Title | Type | Priority | Status |
| :--- | :--- | :--- | :--- | :--- |
| **OV-001** | Establish OmniVoice Engineering Project Control | Task | P0 | **Done** |
| **OV-002** | Fix Console Call Details TypeError (`call.session_id`) | Bug | P0 | **Done** |
| **OV-003** | Fix Carrier Webhook URL Display in Console Modal | Bug | P0 | **Done** |
| **OV-004** | Audit & Reconcile Landing Page Marketing Claims | TechDebt | P1 | **Done** |
| **OV-005** | Real PSTN End-to-End Telephone Validation Test | Spike | P0 | **Done** |
| **OV-006** | Instrument & Evaluate Server-Observed Voice Latency | Task | P1 | **Done** |
| **OV-007** | Real Acoustic Barge-in & Background Noise Rehearsal | Task | P1 | Planned |
| **OV-008** | Real Multilingual Telephone Turn Verification | Task | P1 | Planned |
| **OV-009** | Provider Failure Recovery & Resilience | Feature | P1 | **Done** (Local Fault Injection) |
| **OV-010** | LLM & STT Rate-Limit Handling & Graceful Backoff | Feature | P1 | **Done** (Local Overload Controls) |
| **OV-011A** | Agent Tool + MCP Foundation | Feature | P1 | **Done** (Local integration) |
| **OV-011B** | Sales tools and confirmed business workflow | Feature | P1 | **Done** (Local offline validation) |
| **OV-011** | Database Migration Framework (Alembic) | TechDebt | P2 | Planned |
| **OV-012** | Relational Database Migration (SQLite to PostgreSQL) | Feature | P2 | Planned |
| **OV-013** | Distributed Session Registry & State Hub (Redis) | Architecture | P2 | Planned |
| **OV-014** | Call Second Metering & Quota Enforcement Engine | Feature | P2 | Planned |
| **OV-015** | SaaS Subscription Billing Integration (Razorpay/Stripe) | Feature | P3 | Planned |
| **OV-016** | Backend Production Cloud Container Deployment | Devops | P2 | Planned |
| **OV-017** | Production Observability & OpenTelemetry Tracing | Feature | P2 | Planned |
| **OV-018** | Reconcile SDK Discrepancy (Build Python & TS SDKs) | Feature | P3 | Planned |
| **OV-019** | Granular Multi-Tenant Role-Based Access Control | Security | P3 | Planned |
| **OV-020** | Harden Exotel WebSocket Stream Authentication | Security | P2 | Planned |
| **OV-021** | Antigravity Engineering Environment Hardening | Tooling | P0 | **Done** |
| **OV-022** | Landing Page Premium UI/UX & Frontend Upgrade | Enhancement | P2 | **Done** |
| **OV-023** | Voice Continuity & Natural TTS Pipeline | Enhancement | P1 | **Done** (Gateway Validated) |
| **OV-024** | Natural Dialogue & Graceful Limitation Handling | Enhancement | P1 | **Done** (Gateway Validated) |
| **OV-025** | Unblock Windows Release Gate & Make Semantic Retrieval Loading Resilient | Bug | P0 | **Done** |
| **OV-026** | Premium Real-Time Operations Console | Enhancement | P1 | COMPLETE |
| **OV-027** | Persistent Cloud Backend & Operations Console Deployment | DevOps | P0 | Deferred (deployment pending OV-032) |
| **OV-028** | GitHub Repository Experience & Documentation Navigation | Documentation | P2 | **Done** |
| **OV-029** | Langfuse Research Observability | Feature | P2 | **Done** (Opt-in; synthetic remote smoke) |
| **OV-030** | Agent Evaluation Expansion & Comparative Research Evidence | Research | P1 | **Done** (Synthetic research) |
| **OV-031** | Full Voice Sales-Agent Rehearsal & End-to-End Validation | Research | P1 | **Done** (local loopback; Level C not run) |
| **OV-032** | Cloud Deployment & Validation | DevOps | P1 | Deferred (checkpoint branch; no Railway deployment) |
| **OV-033** | Final Research Consolidation + Demo Readiness | Research | P1 | **Done** on task branch (pending independent review) |
| **OV-034** | Operations Console V2 enterprise UI/UX redesign | Frontend | P1 | **Done** on task branch (pending review) |

---

## Phase 2 (product) — proposed items (added 2026-12-03, process adoption)

Source: product contract in `docs/handoff/claude/02_PHASE2_PRODUCT_CONTRACT.md` (inbound receptionist for Indian service businesses; single-worker Railway MVP). All items are **Planned** and need owner confirmation of scope before work starts. "Phase 2 (product)" is distinct from the older "PHASE 2 — Reliability" in `docs/ROADMAP.md`.

| ID | Title | Type | Priority | Status | Depends on |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **OV-035** | Land and secure account auth + bookings list; `Secure` cookie flag configurable (`OMNI_COOKIE_SECURE`) | Feature | P0 | **Done** (merged to `main` 2026-12-03 from `task/OV-035-account-auth-bookings`; release gate 6/6, 348 tests; independent review done, valid findings fixed, rest deferred to OV-038; pushed, CI green) | owner approval of branch |
| **OV-036** | Commit the Phase 2 product contract; record carrier, language-matrix and role decisions | Task | P0 | **Done** (`docs/PHASE2_PRODUCT_CONTRACT.md`; decisions recorded 2026-12-03: Vobiz, four-tier roles; language matrix, deploy target, appointment model and outbound still open) | owner decisions |
| **OV-037** | Failure-scenario regression suite: no/stale slot, ambiguous confirmation, duplicate confirmation, provider timeout, interruption, disconnect; each with persisted audit result | Test | P0 | **Done** (branch `task/OV-037-failure-scenarios`: `tests/test_failure_scenarios.py`, 11 deterministic tests, mutation-checked; no production change needed) | — |
| **OV-038** | RBAC: owner/admin/operator/read-only, member provisioning (enforce `tenant_members.role`; list a member's tenants in `/api/tenants` and `/api/status`), Origin/CSRF check on cookie-authenticated writes, periodic expired-session purge | Feature | P1 | **Done** (branch `task/OV-038-rbac`; 4 roles enforced, `/api/users` member management, Origin/CSRF check, SSE re-authorisation, session purge; review findings fixed or tracked in OV-046..048; gate 6/6) | OV-035 |
| **OV-039** | Railway productionisation: config, volume, secrets, SQLite backup, rollback, WSS/SSE/`/healthz` verification (builds on OV-027/032/016; static `PORT` audit already PASS) | Deploy | P1 | Blocked (Railway account/plan) | OV-035 |
| **OV-040** | Real-phone acceptance journey with captured evidence (FAQ → qualify → slot → confirm → one booking → console) | Validation | P1 | Planned | carrier path, provider quota, owner present |
| **OV-041** | CI workflow (`.github/workflows/ci.yml`): ruff, `python -m pytest`, landing build | TechDebt | P0 | **Done** (green on `main` 2026-12-03, run 47052515084: backend + landing; fixes: `python -m pytest` path `f8d7d8b`, deflaked `test_stale_cancelled_generation...` `7ef709d`) | - |
| **OV-044** | CI hygiene: bump `actions/checkout`/`setup-python`/`setup-node` for Node 20 deprecation; make `verify-dod.ps1` whitespace gate also run `git diff --check main..HEAD` | TechDebt | P2 | **Done** (green on `main` 2026-12-03, run 47058824140: Actions bumped, gate 6 checks `main..HEAD`) | - |
| **OV-042** | Branch and worktree consolidation: decide merge/abandon for OV-032, KooKoo, conversation-naturalness, brand-logo branches and two `.codex` worktrees | TechDebt | P2 | Report done (`docs/process/OV-042_BRANCH_REPORT.md`, read-only); awaiting owner decisions on the five questions in it | owner decisions |
| **OV-043** | Reconcile docs: PROJECT_STATUS, DEPLOYMENT (Vobiz), PRD scope vs Phase 2 | Docs | P1 | Done on branch (awaiting merge) | OV-036 |
| **OV-046** | Admin audit trail: persist who created/changed/deleted users, role changes and password resets (narrows OV-019) | Feature | P1 | **Done** (branch `task/OV-046-admin-audit-trail`: `audit_log` table, owner-only `GET /api/audit`, Recent activity on the Team page, `tests/test_audit.py`) | OV-038 |
| **OV-047** | Console: Team panel (owner member management), role-aware UI hiding write controls for read-only/operator, browser check for member sign-in | Feature | P1 | **Done** (merged to `main`, CI 47381782893: `static/team.js`, role-aware controls, `tests/browser_team_check.py` in gate 4) | OV-038 |
| **OV-048** | Auth hardening: member create/update/delete and tenant creation commit atomically with their audit row (`Store.batch`); `GET /tools` hides endpoint URL and `auth_env` below admin; audit retention (`OMNI_AUDIT_RETENTION_DAYS`, default 365, 0 = keep) | TechDebt | P2 | **Done** (branch `task/OV-048-auth-hardening`; 365-day retention default confirmed by the owner 2026-12-07; token rotation and tool registration are not audited) | OV-038 |
| **OV-049** | Close Iteration 3 (demo, retro) and open Iteration 4 | Process | P1 | **Done** (branch `task/OV-049-iteration-3-close`) | OV-048 |
| **OV-050** | Self-service password change (current password required, revoke other sessions, audited, console control) | Feature | P1 | **Done** (branch `task/OV-050-change-password`: `POST /api/auth/password`, console Change password, `tests/test_password_change.py`) | OV-038 |
| **OV-051** | Audit coverage for admin configuration: tool registration, line add, knowledge add/delete and outbound dial requests (atomic with the change; the dial is recorded before the carrier is called) | Feature | P2 | **Done** (branch `task/OV-051-audit-config`: `tests/test_audit_config.py`) | OV-046 |
| **OV-052** | Password policy beyond length (deny-list, no email in password) and an offline owner-password reset command (no recovery today if the owner forgets it) | Feature | P2 | **Done on branch** (`task/OV-052-password-policy`: `omnivoice/passwords.py` deny-list, repeats, sequences, email-in-password, applied at setup/create/reset/change but not at sign-in; `python -m omnivoice.reset_owner` resets the owner offline, revokes sessions, audits as `offline-reset`; `tests/test_password_policy.py`) | OV-050 |
| **OV-053** | Audit follow-ups: record carrier-connection secret views, dial outcome and a correlation id, and decide retention for knowledge titles copied into the trail | Feature | P2 | **Done on branch** (`task/OV-053-audit-followups`: `line.connection_viewed` recorded before a Vobiz/Exotel secret URL is returned; `call.dial_requested` carries a `correlation_id` echoed to the caller, with `call.dial_submitted` / `call.dial_failed` (status and error class only) recorded after the carrier call, best effort; knowledge titles stay capped at 120 characters and follow `OMNI_AUDIT_RETENTION_DAYS`, so admins must not put personal data in FAQ questions or file names) | OV-051 |
| **OV-054** | Close Iteration 4 (demo, retro), propose Iteration 5, refresh handoff and status to OV-053 | Docs | P1 | **Done on branch** (`task/OV-054-iteration-4-close`) | OV-053 |
| **OV-055** | Port the OmniVoice logo from `codex/brand-logo-preservation` onto current `main`: console sign-in and header mark, existing landing navbar/footer/favicon (page content and theme unchanged); the branch's two console UX commits (responsive connection, token onboarding) are NOT ported | Feature | P3 | **Done on branch** (`task/OV-055-brand-logo`; owner chose this port 2026-12-07; browser checks assert the images load) | OV-042 |
| **OV-056** | Railway prep rebased from `task/OV-032-cloud-deployment` onto `main`: `tests/test_deployment.py` (platform `PORT`, one worker), OV-032 evidence record. Code was already on `main`; no deploy, no spend. OV-039 stays blocked on a paid Railway plan | TechDebt | P2 | **Done on branch** (`task/OV-056-railway-prep`) | OV-032 |
| **OV-057** | Phase 2 build timeline to 100% implementation against the college schedule (`docs/process/PHASE2_BUILD_TIMELINE.md`) and research paper plan (`docs/research/PAPER_PLAN.md`) | Process | P0 | **Done on branch** (`task/OV-057-timeline-paper-plan`; proposal, needs owner approval) | college schedule |
| **OV-058** | Paper 1: short system paper submitted to a Scopus-indexed journal or IEEE conference by 18 Dec 2026 (Interim Review 1). Draft v1 in `docs/research/PAPER1_DRAFT_v1.md`; IEEE (IEEEtran) LaTeX version `paper/paper1/main.tex`, compiles to 3 pages | Research | P0 | **Draft v1 on branch**; needs venue, base-paper citation, related work, figure, guide review | OV-057 |
| **OV-062** | Experiment A protocol: confirmation protocols under telephone-quality speech (`docs/research/EXPERIMENT_A_CONFIRMATION_PROTOCOL.md`); direction chosen by the owner 2026-12-10 | Research | P0 | **Done on branch** (protocol only; needs guide sign-off; nothing run) | OV-057 |
| **OV-063** | Experiment A stage 1 harness: transcript-level fault injection across P1 to P3 (`omnivoice/confirmation_experiment.py`, `scripts/run_experiment_a_stage1.py`); simulated evidence only; P4 needs session work | Research | P0 | **Done on branch** (498 tests, gate 6/6; results in protocol section 13) | OV-062, OV-067 |
| **OV-064** | Experiment A recording kit: utterance script (`omnivoice/confirmation_corpus.py`), per-speaker sheets (`scripts/make_recording_sheets.py`), recording and labelling guide; recordings themselves still to be made by the team | Research | P0 | **Kit done on branch**; recording needs guide sign-off and speakers | OV-062 |
| **OV-065** | Experiment A audio runs: narrowband and noise degradation through the real STT | Research | P0 | **Tooling done** (`omnivoice/audio_degrade.py`, `scripts/run_experiment_a_stage2.py`; dry run by default; paid calls need `--execute --confirm-calls N`; no new dependency). **Runs wait for recordings and owner spend approval** | OV-063, OV-064 |
| **OV-066** | Experiment A analysis, figures and Paper 2 draft (Wilson intervals, McNemar) | Research | P0 | **Analysis code done** (`omnivoice/confirmation_analysis.py`, `scripts/analyse_experiment_a.py`, 7 tests, fixtures only); figures and Paper 2 draft wait for OV-065 data | OV-065 |
| **OV-067** | Pluggable confirmation policy (`omnivoice/confirmation.py`): exact (default, unchanged), fuzzy, rule-based intent; per-decision observer without caller text; `CONFIRMATION_PROTOCOL` setting | Research/Core | P0 | **Done on branch** (default behaviour proven identical by table and 3,000 random cases) | OV-062 |
| **OV-068** | P4 read-back with a spoken code word: `readback` policy, per-proposal code word in the session prompt, `affirm_code` recording class; default path unchanged | Research/Core | P0 | **Done on branch** | OV-067 |
| **OV-069** | Paper 1: verified references (`docs/research/REFERENCES_VERIFIED.md`), related work, base-paper positioning, wording fixes from the Drive evidence audit, submission-readiness checklist | Research | P0 | **Done on branch**; owner items remain (authors, venue, similarity report, model-name confirmation) | OV-058 |
| **OV-070** | Paper 1 expanded to 6 pages (IEEEtran): research questions, safety requirements, architecture figure, confirmation policies, per-study method, latency table, simulated stage 1 study with table, planned stage 2, discussion, threats to validity, reproducibility | Research | P0 | **Done on branch**; authors, venue, repository link and AI disclosure still owner items | OV-069 |
| **OV-072** | Paper 1 author block (Kevin George, CSE, Amal Jyothi College of Engineering) and acknowledgment with AI-use statement; email, guide co-authorship and statement wording still owner decisions | Research | P0 | **Done on branch** | OV-070 |
| **OV-073** | Research contributions: layer attribution from payload-free telemetry, fault-injection matrix (56 cases), write-safety containment invariants, pass^k reliability estimator; `docs/research/CONTRIBUTIONS.md` | Research | P0 | **Done on branch** | OV-072 |
| **OV-074** | Paper 1 fault-injection section (RQ4, 2 contributions, abstract, limits); review deck slide 10; PROJECT_STATUS and handoff docs updated | Research | P0 | **Done on branch** | OV-073 |
| **OV-075** | Console live-calls polling fallback: if the event stream delivers nothing within 6 s (e.g. Cloudflare quick tunnels buffer SSE), poll `calls?status=active` every 5 s and say so in the status label; stops when the stream delivers. New `tests/browser_live_fallback.py` (stalled-stream test + healthy-stream control), added to gate 4 | Product | P2 | **Done on branch**; tested locally, synthetic data; real tunnel not re-tested after the change | OV-074 |
| **OV-076** | Status docs brought up to date for OV-074/075 (PROJECT_STATUS, handoff 01); local evaluator one-page summary prepared for Review 1 (git-ignored review kit) | Docs | P1 | **Done on branch** | OV-075 |
| **OV-077** | Niche positioning: clinic / outpatient appointment booking (owner decision 2026-12-13). `docs/PRODUCT_NICHE_CLINIC.md` (scope, built vs planned, safety/privacy position, hypothesis H-clinic, agile validation plan); Paper 1 introduction names the clinic application; review deck and summary re-framed. **Positioning only; no code change** | Product | P1 | **Done on branch**; appointment tools, emergency redirect, clinic corpus = January sprint (needs owner scope approval) | OV-076 |
| **OV-078** | Clinic appointment tools for the December launch (owner approval 2026-12-13). `omnivoice/appointments.py`: list_doctors, check_appointment_slots, find_appointment (reads set server-verified selections) and book/cancel/reschedule_appointment, request_callback (confirmation-gated writes, atomic conditional commits, read-back summary with doctor/date/time). Additive tables; tools gated by tenant `vertical` (existing tenants stay `sales`). `omnivoice/emergency.py` fixed urgent-phrase redirect (112, no medical advice). Console API for doctors/slots/appointments; `scripts/seed_clinic_demo.py` synthetic clinic. Evidence: unit/integration/session tests on synthetic data only; no clinic or real call. | Product | P1 | **Done on branch** (`task/OV-078-appointment-tools`); real-clinic pilot and DPDP review not started | OV-077 |
| **OV-080** | Console support for clinic tenants: business-type selector when creating an enterprise, Clinic desk section (doctors list, add doctor, add appointment slot), bookings table relabelled for clinics, tenant list now carries `vertical`. Evidence: `tests/test_appointments_api.py` (3 API tests) and `tests/browser_clinic_console.py` (added to release gate 4), synthetic data only. | Product | P1 | **Done on branch** (`task/OV-080-clinic-console`) | OV-078 |
| **OV-081** | Caller ID for clinic bookings and a scripted end-to-end call. Vobiz `From` number becomes a keyed, tenant-scoped, non-reversible reference (`cid:`; per-database secret, number never stored); book/callback commit the server-resolved reference and ignore a model- or caller-supplied one when caller ID is known; find/cancel/reschedule use it; the reference is withheld from the language-model prompt. `tests/test_clinic_call_e2e.py`: real Vobiz webhook + media websocket, real session/tools/ActionEngine, scripted LLM and speech: book with confirmation, find and cancel on a second call, urgent redirect, privacy assertions. Evidence class: synthetic, non-PSTN. Withheld or spoofed caller ID, relatives booking and SMS confirmation are not handled. | Product | P1 | **Done on branch** (`task/OV-081-caller-id-e2e`) | OV-080 |
| **OV-082** | Research contribution map (R1): `docs/research/CONTRIBUTION_MAP.md` gives, per contribution, a defensible claim, its evidence class, the strongest attack, the answer, and the gap to close; sets scope for R2 (fault matrix on appointment tools plus hostile-proposal cases) and R3 (simulated H-clinic). Documentation only; no new measurements. | Research | P1 | **Done on branch** (`task/OV-082-contribution-map`) | OV-073 |
| **OV-083** | Research R2: fault matrix on the clinic appointment tools plus 15 hostile-proposal cases. `scripts/run_clinic_fault_matrix.py`, `data/research/clinic_fault_matrix.json`, `tests/test_clinic_fault_matrix.py` (smoke + mutation tests). Attribution rules not edited (transfer test). Results: 0 write-safety violations in 42 distinct cases; v1 28/36, v2 30/36 with 6 abstentions and 0 wrong; 15/15 hostile invariants held. Synthetic, scripted providers; own attacks only. | Research | P1 | **Done on branch** (`task/OV-082-contribution-map`) | OV-082 |
| **OV-084** | Research R3: simulated test of H-clinic (content-bearing confirmation vs bare "yes"). `omnivoice/confirmation_content.py` (experimental policies, not registered), `scripts/run_h_clinic_simulation.py`, `data/research/h_clinic_simulation.json`, `tests/test_confirmation_content.py`. Seed 20261214. Unsafe commits at word error 0.2: intent rule 30.5%, echo-any 1.8%, echo doctor+time 0%; cost: every bare "yes" rejected. Simulated, hand-written corpus, trials not independent. | Research | P1 | **Done on branch** (`task/OV-084-h-clinic-simulation`) | OV-083 |
| **OV-086** | Paper 1 update: clinic transfer study (42 cases, 15 hostile proposals), content-bearing confirmation simulation (R3), abstract, contributions, limitations, discussion, reproducibility (596 tests). Built PDF has no overfull boxes or undefined references | Research | P0 | **Done on branch** | OV-083, OV-084 |
| **OV-087** | Onboarding plan (`docs/ONBOARDING_PLAN.md`): guided first-run, separate sign-in, client setup wizard, wording audit (CLIENT / USER terms), staff onboarding. S1 guided first-run, S2 sign-in wording, S4 client wording and a scrollable sign-in panel built and gated (596 tests, 6/6); S3 wizard planned for Review 2; S5 needs schema approval | Product | P0 | **S1, S2, S4 done on branch**; S3, S5 planned | OV-080 |
| **OV-088** | Client-owner roles and invite links (owner-approved 2026-12-15, includes an additive `invites` table). A hospital joins by one-time link and never needs the platform administrator token; client owner is confined to one client (FAQs, knowledge, staff invites) and cannot touch tools, phone lines, outbound dialling, other clients or user admin. Platform setup counts only platform accounts. Tests: `tests/test_client_invites.py` (12, with mutation and race proofs), `tests/browser_invite_check.py` (in gate 4) | Product | P0 | **Done on branch** (`task/OV-087-onboarding-plan`) | OV-087 |
| **OV-089** | Client setup wizard (ONBOARDING_PLAN S3), built on the existing readiness checklist: clinic-aware steps (workspace, doctors, slots, approved answers, phone line, runtime), each gated by role and order, progress derived from data (no schema change), 7 suggested clinic questions with no pre-written answers, new counts-only `GET .../appointment-slots`. Tests: `tests/test_setup_checklist.py`, `tests/browser_wizard_check.py` (gate 4) | Product | P0 | **Done on branch** (`task/OV-089-client-setup-wizard`) | OV-088 |
| **OV-090** | Client sign-in page: once the server is set up, the sign-in screen is for client staff (no administrator-token field, a line saying accounts come from an invite link); the token path moves behind a "Platform admin? Connect with a token" toggle; the one-time setup screen is unchanged and still open to the platform admin. UI only, no schema change. Test: `tests/browser_account_check.py` (assertions added, mutation-checked) | Product | P1 | **Done on branch** (`task/OV-090-client-sign-in`) | OV-088 |
| **OV-091** | Guided first-run setup (design option A): 3 steps (prove you run the server, create the owner account, ready) with a progress indicator, show/hide for token and password, a live 12-character password rule, a Back button and a closing "next steps" panel. New side-effect-free `POST /api/auth/setup/check` rejects a wrong token at step 1 (same proof and rate limit as setup, shared helper). Fields not on screen are disabled so a half-typed value cannot block the step. Invite and sign-in screens unchanged. Tests: `tests/test_setup_check.py` (4), `tests/browser_account_check.py` (walks all steps) | Product | P1 | **Done on branch** (`task/OV-091-guided-setup`) | OV-090 |
| **OV-092** | Documentation housekeeping: sync `docs/PROJECT_STATUS.md` and `docs/handoff/claude/` (`01`, `06`, `08`) with `OV-084`..`OV-093` and `docs/DEPLOYMENT_PLAN.md`. | Docs | P1 | **Done on branch** (`task/OV-092-docs-handoff-sync`) | OV-091 |
| **OV-093** | Client-owner Staff screen: tenant-scoped `GET /api/tenants/{id}/staff` and `DELETE /api/tenants/{id}/staff/{user_id}` (client-owner lists and removes own client's operator/read-only staff; cannot remove self, other client owners, platform admins/owners, or staff of other clients; audited). Console Staff view in Team page + Playwright browser check (`tests/test_client_staff.py`, `tests/browser_invite_check.py`). | Product | P0 | **Done** (`09d2b2d`) | OV-088 |
| **OV-094** | Clinic stress & unscripted live-provider voice/ASR rehearsal: concurrent multi-tenant slot-contention/RAG/capacity stress test (`tests/test_clinic_stress.py`) and dry-run-guarded unscripted clinic voice + ASR degradation script (`scripts/rehearse_live_clinic_agent.py`, reusing `rehearse_voice_sales_agent.py` and `audio_degrade.py`). | Validation | P1 | **Done** (`0e43240`, `8df9faa`) | OV-081, OV-065 |
| **OV-095** | Clinic tool schema & Groq tuning: add missing `"type": "string"` on `time_preference` enum in `check_appointment_slots` and compact clinic tool descriptions (preserving `availability` keyword for dialogue routing). | Bug | P1 | **Done** (`acf7b99`) | OV-078 |
| **OV-096** | Live clinic research metrics & multi-run support: add per-turn latency summary (`p50`, `p95`, `mean` for `first_audio_ms`, `llm_ttft_ms`, `tts_ttfa_ms`), `--runs N`, and `--out` JSON artifact export to `scripts/rehearse_live_clinic_agent.py`. | Research | P1 | **In Progress** (`task/OV-096-clinic-research-metrics`) | OV-094, OV-095 |

## Detailed Backlog Items

### [OV-011A] Agent Tool + MCP Foundation
* **Status:** **Done** (local deterministic integration; physical PSTN tool use not yet verified)
* **Scope:** Tenant-scoped typed tool registry, bounded Groq tool loop, `get_business_profile` read, official MCP 2.3.0 SDK reference read, and the existing ActionEngine write boundary. MCP is disabled by default. No calendar or CRM connector is implemented.

### [OV-011B] Sales tools and confirmed business workflow
* **Status:** **Done** (tenant-scoped local SQLite workflow and offline research harness; no physical PSTN rehearsal)
* **Scope:** Exact lead lookup, date-filtered local slot search, confirmation-gated atomic booking and follow-up through the existing ActionEngine. The current MCP reference server is not a sales backend. External calendar/CRM contracts and physical telephone rehearsal remain future work.

### [OV-029] Langfuse Research Observability
* **Type:** Feature
* **Priority:** P2
* **Status:** **Done** (opt-in exporter, fake-client validation, and later synthetic remote smoke)
* **Dependencies:** OV-011B
* **Description:** Export the scripted sales-tool evaluation as Langfuse case/tool/confirmation observations with measured completion and unsafe-commit scores. Optionally export post-call, allowlisted server timing and tool-count metrics through a bounded background queue. No transcript, audio, knowledge text, caller identifier, tenant identifier, or tool arguments leave OmniVoice. Research export is disabled by default and does not enter the real-time audio path.
* **Acceptance Criteria:**
  1. The 25-case offline evaluation remains unchanged without `--langfuse`; opt-in mode uses the optional Langfuse SDK and explicit credentials.
  2. Completed live calls enqueue at most 20 recent turn projections, with a 64-item process-local queue and drop/failure counters; exporter failure never blocks or fails a call.
  3. Numeric timing fields retain their server-observed/proxy definitions and are not presented as PSTN mouth-to-ear measurements. Scripted-case scores are not described as live model-selection accuracy.
  4. `/api/status` exposes exporter health to administrators only; tenant status omits this global research state.
  5. Payload-redaction, queue-bound, synthetic trace, WebSocket teardown, and existing release checks pass. A later synthetic remote ingest smoke verified connectivity; physical PSTN sales-call tracing remains unverified.

### [OV-030] Agent Evaluation Expansion & Comparative Research Evidence
* **Type:** Research
* **Priority:** P1
* **Status:** **Done** (synthetic live-model and scripted local evaluation; no agentic PSTN claim)
* **Dependencies:** OV-011B, OV-029
* **Scope:** Fixed synthetic routing dataset, actual configured Groq selection-only runs with a predetermined repeated subset, confusion/error analysis, eight scripted business workflows, unchanged 25-case safety baseline, privacy-limited optional Langfuse export, and a careful architectural comparison. This does not change the real-time product path or claim new PSTN validation.
* **Acceptance:** Report full and answered-only routing outcomes with denominator and provider failures, tool argument/write proposal results, deterministic confirmation invariants, server-side latency boundaries, all failed case records, and the project's release gates.

### [OV-031] Full Voice Sales-Agent Rehearsal & End-to-End Validation

* **Status:** **Done** for Level A/B only. Twelve deterministic local-loopback scenarios passed. Seven real Gnani/Groq/Gnani local-loopback attempts were retained, with five failures and two complete passes; attempt 7 passed 20/20 checks. Exactly one local booking followed confirmation in each successful fixture; no failed attempt booked. **Level C physical PSTN was not run.** [Evidence](research/OV-031_VOICE_AGENT_REHEARSAL.md).

### [OV-032] Cloud Deployment & Validation

* **Status:** Deferred final cloud milestone. Preparation is checkpointed on `task/OV-032-cloud-deployment` (`9fe8240a28778218bca8e5287b6534889e8cd1d8`); it is not merged into main. Railway plan/account availability delayed service creation. No Railway service or live cloud call is claimed. Resume only after the account and deployment prerequisites are ready; keep validation and carrier cutover separate.

### [OV-033] Final Research Consolidation + Demo Readiness

* **Status:** **Done** on `task/OV-033-final-research-demo-readiness`, pending independent review and merge. Local smoke and release checks passed; this does not complete OV-032.
* **Scope:** Canonical contribution matrix, metric registry, bounded research conclusion, evidence index and 2–4 minute local demo script/checklist. Correct stale status/architecture claims; no product feature, cloud deployment, merge or push. [Evidence index](research/FINAL_EVIDENCE_INDEX.md).

### [OV-034] Operations Console V2 enterprise UI/UX redesign

* **Status:** **Done** on `task/OV-034-console-v2`, pending review and merge.
* **Scope:** Dark-first operational shell, semantic light mode, all existing console views, read-only call/action inspectors, navigation palette, responsive tables, accessible feedback and masked on-screen Exotel stream credential. Existing API, authentication, telephony, database, and action behavior remain unchanged. [Design system](CONSOLE_V2_DESIGN_SYSTEM.md).

### [OV-001] Establish OmniVoice Engineering Project Control
* **Type:** Task
* **Priority:** P0
* **Status:** **Done**
* **Dependencies:** None
* **Description:** Establish project governance, audit-based reality documentation, phased roadmaps, strict definition of done, and AI agent execution rules.
* **Acceptance Criteria:**
  1. `PROJECT_STATUS.md`, `ROADMAP.md`, `ARCHITECTURE.md`, `DEFINITION_OF_DONE.md`, and `BACKLOG.md` created.
  2. Architecture Decision Record system initialized in `docs/adr/README.md`.
  3. AI workflow rules established in `.agents/rules/`.
  4. No application code modified.

---

### [OV-002] Fix Console Call Details TypeError (`call.session_id`)
* **Type:** Bug
* **Priority:** P0
* **Status:** **Done**
* **Dependencies:** OV-001
* **Description:** In `omnivoice/static/app.js:629`, clicking a call record causes an unhandled JavaScript exception because it references `call.session_id` instead of `call.id`.
* **Acceptance Criteria:**
  1. Replace `call.session_id` with `call.id` in `app.js`.
  2. Safe fallback when turns array is empty or undefined.
  3. Browser E2E check verifies clicking a call row opens the modal without console errors.

---

### [OV-003] Fix Carrier Webhook URL Display in Console Modal
* **Type:** Bug
* **Priority:** P0
* **Status:** **Done**
* **Dependencies:** OV-001
* **Description:** In `omnivoice/static/app.js:617`, the connection modal displays `${window.location.origin}/api/webhooks/${line.provider}/${line.id}` which does not exist in FastAPI routes.
* **Acceptance Criteria:**
  1. Update connection modal to fetch real URLs from `/api/tenants/{tenant_id}/lines/{line_id}/connection`.
  2. Twilio lines display `/telephony/twilio/{line_id}`.
  3. Exotel lines display `/ws/exotel/{line_id}/{token}`.

---

### [OV-004] Audit & Reconcile Landing Page Marketing Claims
* **Type:** TechDebt
* **Priority:** P1
* **Status:** **Done**
* **Dependencies:** OV-001
* **Description:** Reconcile unsupported claims on `landing/` (including unverified PSTN latency SLAs, fictional SDK packages, compliance certifications, production pricing tiers, and unmeasured concurrency) so that marketing copy accurately represents current verified repository capabilities and clearly qualifies roadmap offerings.
* **Acceptance Criteria:**
  1. No customer-facing text presents unimplemented capabilities as available today.
  2. No unverified real-PSTN latency metric is presented as measured fact.
  3. Pricing is clearly identified as indicative/pilot/planned where enforcement does not exist.
  4. Fictional SDK packages replaced by real FastAPI REST endpoints with planned SDK roadmap notes.
  5. Compliance claims (SOC2/HIPAA) removed and replaced by factual security architecture descriptions.
  6. Private VPC/on-prem availability presented as enterprise roadmap items.
  7. Voice sandbox clearly identified as a browser simulation/prototype.
  8. Existing verified capabilities remain confidently presented with clean Next.js build.

---

### [OV-005] Real PSTN End-to-End Telephone Validation Test
* **Type:** Spike
* **Priority:** P0
* **Status:** **Done**
* **Dependencies:** OV-002, OV-003
* **Description:** Place authentic telephone calls from physical mobile handsets over a carrier network (Exotel) through an HTTPS/WSS tunnel to the OmniVoice engine.
* **Acceptance Criteria:**
  1. Real phone call connects and plays greeting within 1500 ms of answer. *(Verified: consistently ~250 ms across 3 physical calls; Call #3: 252.78 ms)*
  2. Caller speech is transcribed and answered by AI with grounded context. *(Verified: Sarvam STT -> FAISS/RAG -> Groq LLM -> Sarvam TTS -> Exotel full-duplex loop across 4 turns in Call #3)*
  3. Call audio is clean without carrier packet underruns. *(Verified: continuous 3200-byte linear16 8kHz framing)*
  4. Complete call record and turn metrics logged in SQLite. *(Verified: persisted in `data/omnivoice.db` with `user_transcript`, `agent_response`, latency percentiles, and zero unhandled errors)*
* **Validation Evidence & Operational Findings:**
  * **3 Physical PSTN Validation Calls**: Executed over Exotel carrier line `+914954269065` to local server via Cloudflare tunnel.
  * **Call #1**: Verified basic inbound media ingress, greeting audio, STT/TTS pipeline, and graceful termination.
  * **Call #2**: Identified turn-taking thrashing where generation-stage transcript collisions caused false `interrupted: true` flags (8/10 turns). Successfully proved true playback barge-in ("Wait") and backchannel suppression ("yeah").
  * **Call #3**: Validated ADR-001 turn-taking stabilization commit (`f1fec4aae6fda87c3280cd5d09e52f76366c0d59`). 109.77-second call, 4 completed conversational turns, 0 false interrupted turns, 0 false carrier clears, 0 false barge-in telemetry events, 0 socket/runtime errors, and full SQLite persistence.
  * **Remaining Quality Scope**: Speech naturalness/choppiness tracked in OV-023; dialogue refusal naturalness tracked in OV-024. PSTN transport, WebSocket lifecycle, and turn-taking repeatability are proven.

---

### [OV-006] Instrument & Evaluate Server-Observed Voice Latency
* **Type:** Task
* **Priority:** P1
* **Status:** **Done**
* **Dependencies:** OV-005
* **Description:** Instrument server-observed stage durations and export privacy-preserving per-turn data. Collect at least 50 valid turns across multiple live sessions for an empirical baseline; physical acoustic mouth-to-ear timing requires a separate synchronized measurement protocol.
* **Acceptance Criteria:**
  1. Record per-stage N, mean, sample standard deviation, min, p50, p90, p95, and max on at least 50 valid turns. *(Verified: 56 valid turns across 6 sessions; 0 exclusions; detailed summary in `docs/OV006_BENCHMARK_RESULTS.md`)*
  2. Label VAD speech-end estimates as proxies and do not infer carrier network transit or acoustic playback from server-only timestamps. *(Verified: explicit research caveats and proxy labelling documented)*
  3. Document boundaries, exclusions, and measurement protocol in `docs/LATENCY_EVALUATION.md` and `docs/OV006_BENCHMARK_RESULTS.md`. *(Verified)*
* **Benchmark Results Summary:**
  * **Dataset Label**: `LIVE GATEWAY SERVER-LATENCY BENCHMARK` (56 valid turns / 6 sessions / 0 exclusions).
  * **Overall Server Turnaround (`final_transcript_to_first_audio_sent_ms`)**: P50 = 774.76 ms, P90 = 1019.79 ms, P95 = 1466.88 ms, Mean = 714.23 ms.
  * **Fast FAQ Cache Turnaround**: P50 = 261.12 ms (3.26x faster than RAG).
  * **Foreground RAG Turnaround**: P50 = 850.21 ms.
  * **Decomposition**: LLM TTFT P50 = 616.00 ms (Groq `openai/gpt-oss-20b`), TTS TTFA P50 = 218.35 ms (Sarvam `bulbul:v3`), Speech Buffering P50 = 17.86 ms, RAG Retrieval P50 = 0.64 ms, Carrier Framing P50 = 0.09 ms.
  * **Research Caveats**: Exotel live PSTN re-validation deferred due to external credit/KYC constraints; physical acoustic mouth-to-ear latency not claimed; 120 ms STT endpoint delay transparently recorded as a test harness offset.

---

### [OV-007] Real Acoustic Barge-in & Background Noise Rehearsal
* **Type:** Task
* **Priority:** P1
* **Status:** Planned
* **Dependencies:** OV-005
* **Description:** Test the `FlexDuo` full-duplex engine under authentic cellular noise conditions (traffic, indoor reverberation, coughing, spoken backchannels).
* **Acceptance Criteria:**
  1. Verify backchannels ("yeah", "ok") do not clear agent speech.
  2. Verify genuine spoken interruption stops agent speech within 500 ms audible time.
  3. Calculate false-interruption and missed-interruption rates.

---

### [OV-008] Real Multilingual Telephone Turn Verification
* **Type:** Task
* **Priority:** P1
* **Status:** Planned
* **Dependencies:** OV-005
* **Description:** Validate live telephony conversations in Hindi (`hi-IN`) and English (`en-IN`), confirming prompt localization and regional pronunciation.
* **Acceptance Criteria:**
  1. Native Hindi speech transcribed accurately by Sarvam STT.
  2. Grounded answers synthesized naturally via Sarvam TTS `shubh` voice.
  3. Confirmation gating phrases operate in native Hindi script and transliteration.

---

### [OV-009] Provider Failure Recovery & Resilience
* **Type:** Feature
* **Priority:** P1
* **Status:** **Done** (Local Fault Injection)
* **Dependencies:** OV-005
* **Description:** Classify provider failures and apply bounded, cancellation-aware recovery to Sarvam/Gnani STT and TTS plus Groq streaming. Preserve carrier generation ownership and the unchanged confirmation-gated action commit path.
* **Acceptance Criteria:**
  1. Retry only classified transient failures, with configurable small limits and capped exponential backoff with jitter; invalid auth, request, configuration, and payloads fail immediately.
  2. Sarvam STT reconnects without replaying audio or transcript events; Gnani STT resubmits one buffered utterance but emits no duplicate final.
  3. TTS and Groq retry only before first emitted output. After partial audio or token output, no phrase or token is replayed. Cancellation and carrier epoch checks override retries.
  4. Exhausted STT and pre-audio LLM paths produce bounded, honest fallback where synthesis is available; TTS failure clears playback and closes cleanly. Provider retry never executes a write action.
  5. Fault-injection tests, existing streaming/action tests, browser E2E, and six release gates pass. Live Gnani resilience over physical PSTN remains unclaimed.

---

### [OV-010] LLM & STT Rate-Limit Handling & Graceful Backoff
* **Type:** Feature
* **Priority:** P1
* **Status:** **Done** (Local Overload Controls)
* **Dependencies:** OV-009
* **Description:** Extend the basic bounded HTTP 429 recovery delivered in OV-009 with quota-aware call admission, provider budget monitoring, provider concurrency gating, audio backpressure, and operational rate-limit reporting.
* **Acceptance Criteria:**
  1. Expose provider quota, in-flight counts, and rate-limit state in `/api/status` without leaking credentials, caller audio, or transcripts. Admin sees full snapshot; tenant sees only own active count and limit.
  2. Apply atomic single-process call admission and per-tenant caps (`MAX_CALLS`, `TENANT_MAX_CALLS`) rejecting saturated calls with WebSocket close code 1013 (`local_capacity_exhausted` / `tenant_capacity_exhausted`).
  3. Gate LLM, TTS, and STT concurrency with modality semaphores and a bounded 50 ms acquire timeout (`ProviderCapacityError`).
  4. Enforce audio and VAD queue backlog ceilings (32 packets, 32,000 bytes) terminating overflow calls cleanly with close code 1013 and `end_reason="audio_queue_overflow"`.
  5. Parse standard HTTP 429 `Retry-After` headers (integer seconds, decimal seconds, HTTP-date) capped at `PROVIDER_BACKOFF_MAX_MS` with immediate cancellation support.
  6. Rate-limit sensitive API endpoints (auth failures, tenant creation, knowledge writes, analytics, dial) using bounded memory sliding windows.
  7. Deterministic unit/integration tests and browser E2E tests pass. Single-process limitation explicitly documented; distributed Redis/PostgreSQL rate limiting remains future work.

---

### [OV-011] Database Migration Framework (Alembic)
* **Type:** TechDebt
* **Priority:** P2
* **Status:** Planned
* **Dependencies:** OV-001
* **Description:** Introduce Alembic to manage database schema evolution declaratively instead of raw string scripts in `store.py`.
* **Acceptance Criteria:**
  1. Alembic initialized with initial migration matching current SQLite schema.
  2. Automated test validates upgrade and downgrade paths.

---

### [OV-012] Relational Database Migration (SQLite to PostgreSQL)
* **Type:** Feature
* **Priority:** P2
* **Status:** Planned
* **Dependencies:** OV-011
* **Description:** Migrate storage layer from local SQLite to PostgreSQL using `asyncpg` with connection pooling, removing the global `asyncio.Lock()` bottleneck.
* **Acceptance Criteria:**
  1. `Store` class abstracted to support PostgreSQL.
  2. Connection pooling configured with configurable pool size.
  3. All 26 tests passing against PostgreSQL test container.

---

### [OV-013] Distributed Session Registry & State Hub (Redis)
* **Type:** Architecture
* **Priority:** P2
* **Status:** Planned
* **Dependencies:** OV-012
* **Description:** Decouple active call sessions from local Python process memory by introducing Redis for call registration, active marks, and cross-worker pub/sub.
* **Acceptance Criteria:**
  1. Active call metadata published to Redis key-value store with TTL.
  2. Multiple Uvicorn workers can query active calls across instances.

---

### [OV-014] Call Second Metering & Quota Enforcement Engine
* **Type:** Feature
* **Priority:** P2
* **Status:** Planned
* **Dependencies:** OV-012
* **Description:** Track billable call duration down to the second per tenant, enforcing monthly minute quotas.
* **Acceptance Criteria:**
  1. `call_usage` records created with exact start and end timestamps.
  2. Outbound/inbound calls blocked with 1013 code when tenant quota is exhausted.

---

### [OV-015] SaaS Subscription Billing Integration (Razorpay/Stripe)
* **Type:** Feature
* **Priority:** P3
* **Status:** Planned
* **Dependencies:** OV-014
* **Description:** Implement subscription plans, payment checkout links, and automatic minute allotment upon webhook confirmation.
* **Acceptance Criteria:**
  1. Razorpay subscription webhook handler updates tenant plan.
  2. Invoices and payment history viewable in console.

---

### [OV-016] Backend Production Cloud Container Deployment
* **Type:** Devops
* **Priority:** P2
* **Status:** Planned
* **Dependencies:** OV-005, OV-012
* **Description:** Package and deploy the backend container to a managed cloud environment (e.g. Render / AWS ECS / Koyeb) with automated model downloading at build time.
* **Acceptance Criteria:**
  1. Dockerfile builds Silero model directly into image.
  2. Cloud health probe passes on `/healthz` and `/readyz`.
  3. Public HTTPS/WSS origin linked to carrier dashboards.

---

### [OV-017] Production Observability & OpenTelemetry Tracing
* **Type:** Feature
* **Priority:** P2
* **Status:** Planned
* **Dependencies:** OV-016
* **Description:** Instrument call pipelines with OpenTelemetry spans tracking audio arrival, VAD decision, STT event, RAG latency, LLM TTFT, and TTS TTFA.
* **Acceptance Criteria:**
  1. Distributed spans exported to OTLP collector.
  2. Prometheus metrics endpoint for active calls and turn latencies.

---

### [OV-018] Reconcile SDK Discrepancy (Build Python & TS SDKs)
* **Type:** Feature
* **Priority:** P3
* **Status:** Planned
* **Dependencies:** OV-012
* **Description:** Create real, tested Python and TypeScript client SDK libraries matching the examples on the marketing website.
* **Acceptance Criteria:**
  1. Python `omnivoice-sdk` package with typed API client.
  2. TypeScript `@omnivoice/sdk` published or structured in monorepo.
  3. Automated integration tests validating SDK against REST endpoints.

---

### [OV-019] Granular Multi-Tenant Role-Based Access Control
* **Type:** Security
* **Priority:** P3
* **Status:** Planned
* **Dependencies:** OV-012
* **Description:** Upgrade binary admin/tenant tokens to an organization membership model with roles (Owner, Admin, Operator, Viewer).
* **Acceptance Criteria:**
  1. User accounts with hashed passwords and session cookies/JWTs.
  2. Scoped permissions on tool registration and document uploads.

---

### [OV-020] Harden Exotel WebSocket Stream Authentication
* **Type:** Security
* **Priority:** P2
* **Status:** Planned
* **Dependencies:** OV-003
* **Description:**
  * The current Exotel stream secret is embedded in the WebSocket URL path (`/ws/exotel/{line_id}/{token}`).
  * URLs may be captured in reverse-proxy, gateway, firewall, or infrastructure access logs.
  * A production-ready design must minimize credential exposure while remaining compatible with Exotel's actual carrier capabilities (as Exotel audio stream applets do not support custom WebSocket handshake authorization headers).
* **Potential Approaches to Investigate:**
  * Short-lived or single-use stream tickets.
  * Signed expiring tokens.
  * Aggressive token rotation.
  * Reverse-proxy / access-log redaction.
  * Gateway-mediated token exchange.
  * Any authentication mechanism officially supported by Exotel.
* **Acceptance Criteria:**
  1. Permanent line credentials are no longer exposed in plaintext across infrastructure logs.
  2. Carrier connectivity remains fully compatible with Exotel's real carrier capabilities.

---

### [OV-021] Antigravity Engineering Environment Hardening
* **Type:** Tooling
* **Priority:** P0
* **Status:** **Done**
* **Dependencies:** None
* **Description:** Upgrade the repository's Antigravity development environment with a minimal set of deterministic engineering safeguards, project-specific workspace skills, CodeRabbit CLI review integration, and automated Definition of Done release gates before real PSTN validation.
* **Acceptance Criteria:**
  1. GSD Core remains absent; no parallel task trackers created.
  2. Official CodeRabbit CLI installed and verified.
  3. Telephony validation workspace skill (`telephony-validation`) created.
  4. Tenant security audit workspace skill (`tenant-security-audit`) created.
  5. Release gate workspace skill (`release-gate`) and deterministic script `scripts/verify-dod.ps1` created.
  6. Release gate script passes all 6 gates (pytest, ruff, Next.js build, browser E2E, git hygiene, whitespace check).
  7. CodeRabbit CLI review executed against uncommitted task diff with findings triaged.
  8. Governance workflow documented with authoritative engineering lifecycle.
  9. Zero secrets exposed; no product/runtime behavior modified.

---

### [OV-022] Landing Page Premium UI/UX & Frontend Upgrade
* **Type:** Enhancement
* **Priority:** P2
* **Status:** **Done**
* **Dependencies:** OV-004
* **Description:** Transform the OmniVoice public landing page from a clean developer-project website into a polished, distinctive enterprise Voice AI infrastructure product website. Redesign focuses on presentation, hierarchy, interaction and layout — not new product claims. All OV-004 truthfulness requirements are preserved.
* **Acceptance Criteria:**
  1. Hero redesigned as editorial split with realtime call visualization on the right.
  2. Architecture section shows a connected pipeline (not disconnected cards).
  3. Developer section rendered as a dark ink high-contrast section.
  4. FeatureGrid replaced by 3 capability pillars with hierarchy.
  5. Navbar simplified to 5 items, version pill removed.
  6. All section backgrounds alternate rhythmically (white / mint / dark).
  7. Typography scale: hero headline ≥ 64px, section headings ≥ 42px, body ≥ 17px.
  8. `prefers-reduced-motion` respected for all animations.
  9. No OV-004 claim qualifications removed or weakened.
  10. `npm run build` passes, all backend tests pass.

---

### [OV-023] Voice Continuity & Natural TTS Pipeline
* **Type:** Enhancement
* **Priority:** P1
* **Status:** **COMPLETE — LIVE TELEPHONY GATEWAY VALIDATED (REAL PSTN RE-VALIDATION DEFERRED)**
* **Dependencies:** OV-005
* **Problem:** Real PSTN audio is intelligible and transport-stable, but long responses sound assembled/choppy. Evidence from PSTN Call #3:
  * Sentence-by-sentence regex splitting triggers discrete TTS WebSocket flush cycles.
  * Long architecture answer produced 7 separate, isolated TTS cycles with zero cross-sentence prosodic continuity.
  * Raw Markdown formatting (`*`, `**`, `–`) reaches TTS and degrades vocalization.
  * Blocking inter-sentence synthesis introduces audible gaps while downstream carrier buffers drain.
  * Exotel 3200-byte partial frame null padding injects up to 137.5 ms of artificial silence per sentence fragment.
  * Per-segment TTS continuity telemetry is currently missing from session metrics.
* **Goal:** Make OmniVoice speech sound like one continuous natural telephone conversation while preserving low first-audio latency and full-duplex barge-in. Require architectural investigation before changing framing or provider behavior.
* **Acceptance Criteria:**
  1. Investigate and document TTS streaming, pipelining, and framing options before implementation.
  2. Strip raw Markdown artifacts and formatting symbols before sending text to speech synthesis.
  3. Eliminate audible artificial sentence-boundary acoustic gaps.
  4. Implement continuous PCM handling without avoidable injected digital null silence.
  5. Preserve low first-audio dispatch latency (<500 ms).
  6. Preserve acoustic playback interruption and carrier clear dispatch.
  7. Validate speech continuity subjectively on authentic physical PSTN calls (deferred pending carrier credit / commercial KYC).
* **Validation Note:**
  * Live bidirectional telephony gateway validation passed (`/ws/audio`).
  * Real carrier/PSTN re-validation is deferred because Exotel trial credit is exhausted and additional credit requires commercial GST/KYC (academic/student project constraint). Historical OV-005 real PSTN evidence preserved.

---

### [OV-024] Natural Dialogue & Graceful Limitation Handling
* **Type:** Enhancement
* **Priority:** P1
* **Status:** **COMPLETE — LIVE TELEPHONY GATEWAY VALIDATED (REAL PSTN RE-VALIDATION DEFERRED)**
* **Dependencies:** OV-005
* **Problem:** Anti-hallucination grounding behavior is factual but conversationally mechanical. Observed failure pattern in PSTN Call #3:
  * Caller asks unavailable fact (pricing) -> assistant states limitation -> assistant asks clarification (organization name) -> caller provides clarification -> assistant repeats essentially the same limitation.
* **Goal:** Preserve strict factual grounding while making limitations and refusals natural, conversational, and helpful.
* **Target Dialogue Policy:**
  * `ACKNOWLEDGE -> STATE LIMITATION NATURALLY -> OFFER AVAILABLE HELP / NEXT BEST ACTION`
* **Acceptance Criteria:**
  1. Never fabricate unavailable information or hallucinate capabilities.
  2. Avoid repetitive refusal loops and robotic verbatim reiteration.
  3. Do not prompt the caller for clarification when the missing information cannot change the outcome.
  4. Gracefully redirect the caller toward capabilities and business knowledge actually available on the line.
  5. Maintain concise, telephone-friendly phrasing appropriate for voice dialogue.
* **Validation Note:**
  * Live bidirectional telephony gateway validation passed (`/ws/audio`).
  * Real carrier/PSTN re-validation is deferred because Exotel trial credit is exhausted and additional credit requires commercial GST/KYC. Historical OV-005 real PSTN evidence preserved.

---

### [OV-025] Unblock Windows Release Gate & Make Semantic Retrieval Loading Resilient
* **Type:** Bug
* **Priority:** P0
* **Status:** **Done**
* **Dependencies:** None
* **Description:**
  * FAISS was eagerly imported at top-level module import time in `omnivoice/rag.py`.
  * On the Windows development host, OS Application Control (WDAC/AppLocker) prevents `_swigfaiss.pyd` from loading, raising `ImportError` on any import of `omnivoice.app` or `omnivoice.rag` even when `OMNI_SEMANTIC_ENABLED=false`.
  * This blocked `tests/test_api.py`, `tests/test_core.py`, `tests/browser_check.py`, and `scripts/verify-dod.ps1`.
* **Acceptance Criteria:**
  1. Module import of `omnivoice.rag` and `omnivoice.app` does not eagerly import FAISS.
  2. When `semantic_enabled=False`, OmniVoice starts normally with exact FAQ and lexical document retrieval, never importing FAISS.
  3. When `semantic_enabled=True` and FAISS is available, semantic retrieval behavior and indexing operate unchanged.
  4. When `semantic_enabled=True` but FAISS is unavailable, the system explicitly reports degraded retrieval in readiness and diagnostics (`SEMANTIC_BACKEND_UNAVAILABLE`) while safely degrading to lexical retrieval without crashing.
  5. Deterministic unit and integration tests verify all semantic states and module import independence.
  6. All 6 release gates in `scripts/verify-dod.ps1` pass on Windows.

---

### [OV-026] Premium Real-Time Operations Console
* **Type:** Enhancement
* **Priority:** P1
* **Status:** COMPLETE
* **Dependencies:** OV-025
* **Purpose:** Turn the existing vanilla console into an operations surface grounded in actual tenant data, with an authenticated single-worker live call event stream.
* **Scope:** Overview, voice-agent workspace, phone numbers, knowledge, live calls, paginated history, call inspector, actions, analytics, and responsive/accessibility improvements. No voice-engine, billing, recording, RBAC, or multi-worker implementation.
* **APIs:** Existing tenant APIs are reused. `GET /api/tenants/{tenant_id}/calls` gains optional bounded filters/pagination while preserving the default JSON-list response. `GET /api/tenants/{tenant_id}/analytics` returns database-aggregated call metrics. `GET /api/tenants/{tenant_id}/events` streams tenant-scoped SSE events over bearer-authenticated fetch.
* **Realtime behavior:** `call.started`, `call.turn`, and `call.ended` events contain bounded session metadata and recorded turn previews; no audio, carrier secret, or action arguments. A bounded in-memory queue per listener supports this single-worker prototype. The browser reconnects after transient stream loss and fetches a snapshot for current active calls on workspace refresh.
* **Limitations:** Caller number, historical line association, detailed end reason, and production uptime are not stored. Live events do not cross workers or survive restart. First-audio values are server outbound timing, not acoustic mouth-to-ear measurements. Carrier connection is not inferred from local number registration.
* **Acceptance:** Tenant isolation and authentication tests pass, browser workflows cover the new screens and legacy metrics, and the repository release gate passes before review.

---

### [OV-027] Persistent Cloud Backend & Operations Console Deployment
* **Type:** DevOps
* **Priority:** P0
* **Status:** Deferred for remote validation with OV-032; local container and guide preparation exists, but no Railway service is deployed.
* **Dependencies:** OV-025, OV-026
* **Purpose:** Deploy OmniVoice backend and Operations Console to persistent public cloud infrastructure with stable HTTPS/WSS endpoints and durable volume storage.
* **Scope:** Single-service container hardening, Silero model baking, persistent volume specification for SQLite, deployment guide documentation, health/readiness endpoints, and Exotel cutover procedure.
* **Acceptance:** Container builds self-contained, `/healthz` and `/readyz` pass remotely, Operations Console loads securely, and deployment documentation is complete. Remote checks and Exotel cutover remain unverified.

---

### [OV-028] GitHub Repository Experience & Documentation Navigation
* **Type:** Documentation
* **Priority:** P2
* **Status:** **Done**
* **Dependencies:** None
* **Purpose:** Make the public repository immediately understandable without presenting targets, gateway benchmarks, or planned production features as achieved facts.
* **Scope:** README hierarchy and diagrams, a lightweight static visual, linked developer details, contribution guidance, and a review template. No application behavior changes.
* **Acceptance:** Local links and heading anchors resolve, Mermaid blocks parse, existing setup/action details remain available, and benchmark claims retain their measurement boundary.

---

### [OV-028A] Gnani Speech Provider Foundation
* **Type:** Engineering
* **Priority:** P1
* **Status:** Complete
* **Dependencies:** None
* **Purpose:** Prepare optional Gnani STT/TTS selection while retaining Sarvam as the active default.
* **Scope:** Safe configuration parsing, explicit provider selection boundary, readiness blockers for unimplemented Gnani contracts, focused regression tests, and setup guidance. No Gnani network calls.
* **Acceptance:** Sarvam calls remain unchanged; selecting Gnani never reports ready or starts a live call; no credential is exposed; all six release gates pass.

---

### [OV-028B] Gnani Prisma STT Integration
* **Type:** Engineering
* **Priority:** P1
* **Status:** Complete
* **Dependencies:** OV-028A
* **Purpose:** Integrate Gnani Prisma transcription via verified REST STT endpoint while keeping Sarvam default and preserving all duplex/barge-in invariants.
* **Scope:** GnaniSTT adapter with utterance buffering and WAV conversion, request formatting for https://api.vachana.ai/stt/v3, language mapping, error isolation, unit and integration tests. Gnani TTS remains unimplemented.
* **Acceptance:** STT_PROVIDER=gnani transcribes speech utterances; Sarvam remains default; Gnani TTS fails closed; secret keys are never leaked; all release gates pass.

---

### [OV-028C] Gnani Timbre Streaming TTS
* **Type:** Engineering
* **Priority:** P1
* **Status:** Complete
* **Dependencies:** OV-028A, OV-028B
* **Purpose:** Integrate Gnani Timbre streaming synthesis via verified WebSocket endpoint while keeping Sarvam default and preserving all duplex/barge-in invariants.
* **Scope:** GnaniTTS adapter connecting to `wss://api.vachana.ai/api/v1/tts`, warm standby rotation, barge-in cancellation safety, 8 kHz linear PCM streaming, language and voice catalog validation, comprehensive mocked unit tests, live smoke testing.
* **Acceptance:** TTS_PROVIDER=gnani streams audio with low latency (~233 ms observed TTFA); TTS_PROVIDER=sarvam remains default; barge-in and cancellation rotate sockets cleanly; no credentials leaked; all release gates pass.

---

### [OV-028D] Live Gnani End-to-End Validation
* **Type:** Validation & Documentation
* **Priority:** P1
* **Status:** Complete
* **Dependencies:** OV-028A, OV-028B, OV-028C
* **Purpose:** Empirically validate real Gnani STT (Prisma) and TTS (Timbre) together through the OmniVoice pipeline prior to merging.
* **Scope:**
  - Live Gnani STT smoke verification using synthetic utterance generated via Gnani TTS.
  - Audio format empirical validation: tested both 8 kHz and 16 kHz WAV containers against Gnani Prisma REST STT (`https://api.vachana.ai/stt/v3`). Both accepted; 16 kHz preserved domain terminology more accurately while 8 kHz had lower latency.
  - Language check: English (en-IN) and smoke validation for Malayalam (ml-IN) producing native Malayalam script.
  - Integrated `CallSession` live test with `STT_PROVIDER=gnani` and `TTS_PROVIDER=gnani`, testing greeting synthesis, STT turn transcription, FAQ resolution, Timbre streaming synthesis, and carrier framing.
  - Barge-in verification: interruption closes active WebSocket, cancels playback, flushes buffer, rotates generation ID, and re-establishes a fresh socket without stale audio leakage.
  - Provider failure behavior: timeout and connection-close degradation validated cleanly.
  - Note: Physical Exotel PSTN validation is deferred due to exhausted carrier trial credits (no physical PSTN claim is made; live gateway / loopback transport validated).
* **Acceptance:** Real STT and TTS live flows validated; all 6 Definition of Done gates pass; zero credentials leaked; Sarvam remains default.
