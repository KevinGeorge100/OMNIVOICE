# Phase 2 build timeline: 10 Dec 2026 to 31 Mar 2027

Status: **proposed 2026-12-10, needs owner approval.** Source of the dates: the college schedule "23CSD416 Project Phase II" (PDF in the owner's Downloads). Marks: diary and attendance 10, Interim Review 1 30, Interim Review 2 30, Final Review 50, report 20, coordinator 10 = 150.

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

## 3. Timeline

Today is Thursday 10 Dec. **Code freeze is Fri 8 Jan** so the Interim Review 2 demo (11 to 22 Jan) is a rehearsed working system, not a branch in progress.

| Window | Build | Research and paper | College deliverable |
|---|---|---|---|
| **Thu 10 to Fri 18 Dec** (Interim Review 1) | Settle section 2 decisions. Prepare a local demo of the working modules (script and slides). Fix anything the demo exposes. No new features. | **Draft the full paper (v1) by Mon 14 Dec; revise and submit by Fri 18 Dec** (section on venues in `docs/research/PAPER_PLAN.md`). | **Interim Review 1: 90% implementation demo + presentation + paper submitted.** Start the diary from 1 Dec using the git history. |
| Sat 19 Dec to Sun 3 Jan | Build the agreed gaps from G. If a paid plan exists, deploy to Railway (F). Otherwise set up the tunnel runbook. First real-call rehearsal (E) with the owner present. | Collect real-call logs and latencies for the paper's evidence table. | Diary entries weekly, signed by the guide. |
| Mon 4 to Fri 8 Jan | Bug fixing only. **Code freeze Fri 8 Jan.** Full gate green. | Update paper results with real-call evidence. | Rehearse the demo twice. |
| **Mon 11 to Fri 22 Jan** (Interim Review 2) | Fixes only. | Paper stays under review; no new claims. | **Interim Review 2: 100% implementation, working system demo.** |
| Sat 23 Jan to Sun 28 Feb | Real-PSTN evidence campaign (E, H): the acceptance journey repeated, acoustic barge-in, noise, the agreed languages. Soak test, backup and restore drill. Fixes with tests. | Respond to reviewer comments. Add a measured physical-PSTN latency distribution if the calls allow. | Weekly diary. |
| **Mon 1 to Fri 5 Mar** | None. | Final evidence tables. | **Report prepared and submitted 5 Mar.** |
| Sat 6 to Sun 21 Mar | None, except showstoppers. | Final paper figures. | Presentation (15 min) and demo (10 min), rehearsed. Check I²U or similar competitions. |
| **22 to 24 Mar, 30 to 31 Mar** | None. | None. | **Final Review.** Upload report PDF, presentation and diary to aes and the shared folder. |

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
