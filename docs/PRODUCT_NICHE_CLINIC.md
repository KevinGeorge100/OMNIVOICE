# OmniVoice: niche positioning, clinic appointment booking

**Status:** Positioning decision, 2026-12-13 (owner choice: clinic and hospital outpatient appointments; positioning only before Interim Review 1). **No clinic-specific code exists yet.** Everything below separates what exists today from what is planned.
**Evidence rule:** all results quoted anywhere in this repository come from synthetic, scripted, simulated or loopback runs plus one controlled phone call. None comes from a clinic, a patient or real appointment data.

## 1. Niche statement
OmniVoice is a **telephone appointment desk for outpatient clinics and small hospitals**. It answers the clinic's phone, answers routine questions from the clinic's approved information, and books, reschedules or cancels an appointment **only after the patient has clearly confirmed the exact doctor, date and time**.

One-line pitch: *the voice agent that never books the wrong appointment, and can show its record of why.*

## 2. Why this niche
| Reason | Why it fits OmniVoice |
|---|---|
| A wrong booking has a real cost | A wasted doctor slot or a patient arriving at the wrong time. Our central safety property (no write without verified spoken consent, executed once) is the product, not a feature. |
| Appointment slots are scarce and unique | The slot table already enforces one booking per slot with a conditional commit. Double booking is blocked by construction. |
| Callers are mid-task and mid-sentence | Patients interrupt, change their mind and hedge; the confirmation gate cancels on any non-confirmation turn. |
| Routine questions dominate the phone | Timings, departments, doctor days, location, fees, preparation instructions: this is approved-FAQ retrieval, which is already built. |
| Local, reachable stakeholders | Clinics in Kerala can be interviewed and shown a demo. This is the validation route we lack for the other niches. |
| Original proposal and personas already name clinics | `docs/PRODUCT_PERSONAS_AND_VISION.md` lists healthcare clinics as the first tenant type. |

## 3. Users
- **Buyer and operator:** the clinic's front-desk or administrative lead. Uploads FAQs, sets the greeting and confirmation phrase, reviews bookings and the audit trail in the console.
- **End user:** the patient or relative calling to book, move or cancel an appointment, or to ask a routine question.
- **Not a user:** a clinician. The agent does not give medical advice.

## 4. Scope
**In scope for the niche (planned, see section 6 for what exists):**
1. Answer routine questions from approved clinic information: opening hours, departments, doctor availability days, location, parking, fees list, what to bring.
2. Book, reschedule or cancel an appointment through the action engine with spoken confirmation of doctor, date and time.
3. Hand over to a person for anything else (leave a callback request).
4. A clear spoken redirect for urgent or emergency situations, with no triage attempted.

**Out of scope:** diagnosis, triage, medication or dosage advice, test-result disclosure, payments, insurance claims, integration with hospital information or electronic-record systems, and any claim about languages other than the configured English (India) demo.

## 5. Safety and privacy position
- **Medical safety:** the agent must never present itself as clinical advice. Urgent-sounding calls get a fixed redirect to emergency services and a human. *This behaviour is a requirement, not yet built or tested.*
- **Patient data:** health-related personal data is sensitive. The project uses **synthetic data only**. Before any real clinic pilot, a data-protection review under India's applicable law (the Digital Personal Data Protection Act, 2023, and any sector rules), clinic consent, a call-recording notice and a retention policy are needed. **This is UNKNOWN territory for the team; get qualified advice before a pilot. Nothing here is legal advice.**
- **Existing controls that carry over:** payload-free telemetry (no transcript or audio in exported traces), audit trail, role-based access, per-tenant isolation.

## 6. What exists today, and what must be built
| Capability | State |
|---|---|
| Staged, playback-armed, confirmation-gated writes with once-only commit | **Built and tested** (scripted evidence) |
| Unique-slot booking with conditional commit | **Built and tested** for demo slots |
| Approved-FAQ retrieval and fast path | **Built** |
| Operations console, roles, audit, call history | **Built** |
| Four confirmation policies (exact, fuzzy, intent, read-back) | **Built**; Experiment A stage 1 simulated, recorded stage pending |
| Failure-layer attribution and fault-injection harness | **Built**, synthetic |
| Appointment domain: departments, doctors, per-doctor slots | **Built (OV-078), unit/integration tested on synthetic data.** Tables `doctors`, `appointment_slots`, `appointments`, `callback_requests`; tools visible only to tenants with `vertical: clinic`. |
| Reschedule and cancel appointment tools | **Built (OV-078)**, atomic, confirmation-gated, tested incl. a two-call race. |
| Patient identification (caller number versus stated name, relative booking) | **Partly built:** appointments are found by a contact reference the caller states; no caller-ID matching, no relative-booking rules. Design still needed. |
| Read-back of doctor, date and time as the confirmation content (policy P4 applied to appointments) | **Built (OV-078):** the staged summary names patient, doctor, department, date and time; tested. Whether it lowers unsafe commits (H-clinic) is **untested**. |
| Emergency redirect | **Built (OV-078) as a fixed keyword safety net, not triage:** conservative phrase list, fixed spoken reply naming 112, only for clinic tenants, unit-tested. No human hand-off (no transfer tool). Coverage of real caller language is **UNKNOWN**; no Hindi/Malayalam phrases. |
| Clinic-specific Experiment A corpus (names, doctors, dates, times) | **Not built** |
| Malayalam or Hindi | **No claim.** Not validated. |
| Real clinic, real patients, real appointment systems | **None** |

## 7. Research angle in this niche (hypothesis, not a result)
Appointments carry **high-entropy slot content** (doctor name, date, time). A bare "yes" to a mis-heard proposal commits the wrong appointment. **Hypothesis H-clinic:** content-bearing confirmation (the patient repeats or acknowledges the doctor, date and time) lowers unsafe commits compared with a bare "yes", at an acceptable false-reject cost. This is untested. Experiment A stage 1 was simulated on generic phrases and says nothing yet about appointment wording. Testing H-clinic needs a clinic-specific phrase corpus and the recorded-speech stage.

## 8. Success measures to adopt (targets are placeholders, set with the guide)
- **Wrong-booking rate** (unsafe commits): the primary safety metric; the current evidence class is simulated.
- **False-reject rate** on genuine confirmations.
- **Task completion** and **hand-off rate** to a human.
- **Server turnaround**: currently P50 775 ms against a 500 ms goal (gateway harness).
- No numeric acceptance targets are fixed here. Fixing them is a decision for the owner and guide.

## 9. Validation plan (agile, flexible scope, fixed review dates)
| When | What | Needs |
|---|---|---|
| Before 16-17 Dec | Re-frame deck, summary and paper introduction; clinic demo narration using the existing flow | Done in this task |
| January sprint (before Review 2, 11-22 Jan) | Appointment tools (doctor, department, slot; book, reschedule, cancel) through the action engine, with tests; emergency redirect; clinic FAQ pack | Owner approval of scope |
| January sprint | Clinic-specific phrase corpus and rerun of Experiment A stage 1 | None (free) |
| Review 2 to report (5 Mar) | One stakeholder interview with a clinic; recorded-speech stage if speakers and approvals are in place | Owner outreach; guide sign-off; spend approval for paid recognition |
| Final review (22-31 Mar) | Paper and report with the clinic niche as the stated application | |

## 10. Non-claims
We do not claim: a clinic pilot, a deployed hospital integration, clinical safety, multilingual support, production readiness, any latency under 500 ms, or that no competitor offers confirmation-gated booking (we have not surveyed the market).

## Appendix A. Synthetic clinic profile for demonstration
Fictional "Sunrise Medical Clinic" (Personas document already uses this name). All details are invented and must be presented as synthetic.

Suggested approved FAQs to enter in the console for the demo (data only; no code change):
1. *What are your opening hours?* Monday to Saturday, 9 am to 5 pm. Closed on Sundays.
2. *Which departments do you have?* General medicine, paediatrics and dermatology.
3. *Which days does the paediatrician see patients?* Tuesdays and Thursdays.
4. *Where are you located?* Synthetic address for demonstration only.
5. *What should I bring to my first visit?* Photo identification and any earlier reports.
6. *How do I book an appointment?* Tell me the department and a preferred day; I will offer available times and book only after you confirm.
7. *Do you give medical advice over the phone?* No. For medical advice please see the doctor. In an emergency contact emergency services.

## Appendix B. Demonstration narration (what is real and what is mapped)
The booking tool in the current build is the generic slot-booking tool (`schedule_demo`), not an appointment tool. Say so. Narrate it as "the same confirmation and once-only commit that the appointment tools will use", and do not describe the slots as doctors' appointments. Show: (1) clinic FAQs answered, (2) a booking that waits for the spoken confirmation, (3) a refusal or hedge that books nothing, (4) a repeated "yes" that does not double book. State that the appointment domain is the January sprint.
