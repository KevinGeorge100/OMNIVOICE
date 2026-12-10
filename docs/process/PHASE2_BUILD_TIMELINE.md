# Phase 2 build timeline: 10 Dec 2026 to 31 Mar 2027

Status: **proposed 2026-12-10, agile (sprint-based) per owner instruction; needs owner approval.** Source of the dates: the college schedule "23CSD416 Project Phase II" (PDF in the owner's Downloads). Marks: diary and attendance 10, Interim Review 1 30, Interim Review 2 30, Final Review 50, report 20, coordinator 10 = 150.

Rules that still apply (`CLAUDE.md`, `docs/process/ENGINEERING_PROCESS.md`): `task/OV-XXX` branches, gate before review, owner approval for every commit/push/merge, evidence classes kept separate, no claim without direct evidence, no live call or paid service without the owner saying yes.

## 1. What "100% implementation" means

Taken from `docs/PHASE2_PRODUCT_CONTRACT.md` (launch target and the non-negotiable acceptance journey). Each line is a checkbox the owner can tick at Interim Review 2.

| # | Requirement | State on 2026-12-10 | Evidence class it will have |
|---|---|---|---|
| A | Accounts, four roles, member management, audit trail, password policy and recovery | Done, merged, CI green | Automated + browser checks |
| B | Failure scenarios each with state, caller outcome, audit row, test (no/stale slot, ambiguous or duplicate confirmation, provider timeout, interruption, disconnect) | Done (11 tests) | Scripted |
| C | Operations Console: calls, bookings, actions, audit timeline | Done | Browser checks |
| D | One verified carrier path (Vobiz), inbound | Code done; one controlled real call on 2026-10-26 | Real PSTN (historical) |
| E | **Acceptance journey on a real call**: FAQ answered, requirement qualified, only valid slots offered, explicit confirmation, exactly one booking, console shows it (OV-040) | **Not done** | Real PSTN (must be captured) |
| F | **Deployed** single-worker service with durable storage, HTTPS/WSS, health checks, backup and rollback (OV-039) | **Not done; blocked on a paid Railway plan** | Live deployment |
| G | **Open product decisions settled and built**: language matrix, appointment model, outbound dialing in or out of launch | **Open** | Depends on the decision |
| H | Real acoustic barge-in and noise rehearsal (OV-007), real multilingual turn check (OV-008) | Not done | Real PSTN |

A to D are finished. The remaining 100% is E to H, and all of it depends on decisions or access only the owner can give.

## 2. Decisions needed first (by Sat 12 Dec)

| Decision | Options | Recommendation | Why it blocks |
|---|---|---|---|
| Language matrix | English only, or English plus named Indian languages | English plus at most one more, only if a real-call check passes | Decides OV-008 and the paper's claims |
| Appointment model | Keep demo slots for leads, or add service type, staff, duration | Keep slots; add service type and duration only | Decides the size of the build |
| Outbound dialing | In launch gate, or out of scope | Out of the launch gate; keep the feature behind its flag | Outbound is unverified on Vobiz and costs money |
| Deploy host and budget | Railway paid plan, or run locally behind a tunnel | Decide whether you will pay; keep the tunnel as the fallback | Decides F |
| Guide and evaluator names, expected demo content, paper venue | Ask the guide | Ask the guide this week | Review 1 is already open |

## 3. Agile plan: fixed dates, flexible scope

Owner instruction 2026-12-10: the timeline is agile. The four college events are **fixed release dates**; what ships at each one is decided by sprint planning, not promised in advance.

### Working agreement

- **Sprints** are one week until Interim Review 2 and two weeks after it. Each has a goal, a short list of committed backlog items, and an exit check.
- **Backlog** is `docs/BACKLOG.md`, ordered by priority. It is re-ordered at every sprint planning; new work enters only through it (`OV-XXX`).
- **Priorities (MoSCoW)** decide what is dropped when time runs short: Must stays, Could goes first.
- **Stand-up** is the daily diary entry (what was done, what is next, what blocks). It is also the college diary, signed by the guide weekly.
- **Sprint close:** demo what works, run the release gate, short retro (one change for next sprint), update `docs/PROJECT_STATUS.md` and the backlog.
- **Definition of done** is `docs/DEFINITION_OF_DONE.md`: tests, gate 6/6, review, docs, owner-approved merge, CI green.
- **Change rule:** a college date never moves; scope does. If a sprint slips, the lowest-priority item leaves the sprint and goes back to the backlog.

### Priorities for 100% implementation

| Priority | Items |
|---|---|
| **Must** | Acceptance journey demonstrated end to end (E): on a real call if quota allows, otherwise on the local tunnel with that stated plainly. Open decisions settled and built (G). Paper submitted (Review 1). Report and final demo. |
| **Should** | Cloud deployment on a paid host (F). Real acoustic barge-in and noise check (H, OV-007). |
| **Could** | A second language on a real call (OV-008). Outbound dialing in the launch gate. Backup and restore drill, soak test. |
| **Won't (this phase)** | Multi-worker, billing, external CRM or calendar, per the Phase 2 contract. |

### Sprints and release milestones

Today is Thu 10 Dec. Sprint 1 starts now.

| Sprint | Dates | Sprint goal | Candidate items (re-planned at the start) | Release milestone at the end |
|---|---|---|---|---|
| S1 | Thu 10 to Thu 17 Dec | Be ready to show and submit | Decisions in section 2; demo script and slides; paper draft v1 (14 Dec), guide review, submit | **Interim Review 1 (window ends Fri 18 Dec): 90% demo + paper submitted** |
| S2 | Fri 18 to Thu 24 Dec | Close the biggest product gap | Build the decided appointment model or language scope; first tunnel or deploy setup | Working build with the gap closed |
| S3 | Fri 25 to Thu 31 Dec | First real-call evidence | OV-040 rehearsal with the owner present (needs approval and quota); fix what it exposes | First captured acceptance journey (real or local, labelled) |
| S4 | Fri 1 to Thu 7 Jan | Stabilise | Bug fixes only, gate 6/6, demo rehearsal; code freeze Fri 8 Jan | Release candidate |
| S5 | Fri 8 to Thu 15 Jan | Show 100% | Interim Review 2 demo; fixes from feedback | **Interim Review 2 (11 to 22 Jan): 100% implementation, working system** |
| S6 | Fri 16 to Thu 22 Jan | Absorb review feedback | Fixes and polish agreed at the review | Review 2 finished |
| S7 | Fri 23 Jan to Thu 5 Feb | Real evidence, round 1 | Repeated acceptance journeys, barge-in and noise (OV-007), latency log; paper results updated | Evidence set v1 |
| S8 | Fri 6 to Thu 19 Feb | Real evidence, round 2 and hardening | Second language (OV-008) if still wanted, soak test, backup and restore drill; reviewer replies on the paper | Evidence set v2 |
| S9 | Fri 20 Feb to Thu 5 Mar | Report | Final evidence tables, report written with the guide | **Report submitted Fri 5 Mar** |
| S10 | Fri 6 to Thu 19 Mar | Rehearse | Presentation (15 min) and demo (10 min), I²U or similar competition check, showstopper fixes only | Final-ready build |
| S11 | Fri 20 to Tue 31 Mar | Final Review | Upload report PDF, presentation and diary to aes and the shared folder | **Final Review (22 to 24 Mar, 30 to 31 Mar)** |

Each sprint's committed items are decided on its first day from the backlog and the evidence so far. The table is a forecast, not a promise: if S3 finds no Vobiz quota, the real-call work moves and the tunnel demo covers E.

## 4. Work items (proposed, not yet in the backlog)

| Proposed item | Needs | Notes |
|---|---|---|
| OV-057 Timeline and paper plan (this document) | none | Docs only |
| OV-058 Research paper v1 and submission | venue, base paper identified, guide's review | See `PAPER_PLAN.md` |
| OV-059 Interim Review 1 demo script and slides | decisions in section 2 | Local, no live call |
| OV-040 Real-phone acceptance | owner present, Vobiz quota, spend approval | Also feeds the paper |
| OV-039 Railway deploy | paid plan, spend approval | Fallback: tunnel runbook |
| OV-060 Appointment-model build (if decided) | decision | Size depends on the decision |
| OV-007, OV-008 Acoustic barge-in and multilingual real-call checks | OV-040 working first, spend approval | Real PSTN evidence |
| OV-061 Backup and restore drill, soak test | deploy target | Hardening |

## 5. Risks

1. **Real-call access and money.** Vobiz quota and a paid host are the main risk to items E and F. Fallback: demonstrate locally through a tunnel and state plainly that no cloud deployment exists.
2. **One-week paper deadline.** Review 1 asks for a submitted paper by 18 Dec; a quality paper needs a real venue, so confirm with the guide today what counts as "submission".
3. **Scope growth.** Every item not in section 1 waits until after Interim Review 2.
4. **Evidence gaps.** There is no complete physical-PSTN latency distribution and the sub-500 ms target is not achieved. The paper and the demo must not claim it.
5. **Unverified Phase 1 base paper.** The base paper is not in the repository (`docs/research/FINAL_RESEARCH_CONCLUSION.md`). Its citation must be found before submission.
