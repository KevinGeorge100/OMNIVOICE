# Contribution map: what to claim, with what evidence, against what attack

Written 2026-12-14 (OV-082, step R1). Numbers are copied from `CONTRIBUTIONS.md` and `FINAL_METRICS_REGISTRY.md`; nothing new was measured here. Evidence classes follow the registry. **No result below comes from a real clinic, a real patient, a real caller or the telephone network** (one controlled PSTN call exists from 2026-10-26 and is not used as evidence for any contribution).

## The one-paragraph statement (say this, in this order)

> Voice agents that book appointments by telephone can commit an action the caller did not accept, because speech recognition makes errors and callers say ambiguous things. OmniVoice is a telephony voice receptionist whose writes can happen only through a staged, playback-acknowledged, spoken-confirmation lifecycle with a once-only commit. We contribute (1) that lifecycle and a fault-injection study showing no unsafe write under 56 injected single-layer fault cases, (2) a payload-free method for naming the failing layer of a call, and (3) a measured trade-off between how strict the confirmation rule is and how many genuine confirmations it rejects, so far on simulated text faults. All results are synthetic, scripted or simulated; the recorded-speech stage and any clinic or real-caller evaluation are future work.

## How many contributions can honestly be claimed

Three, if each is worded at its evidence level. Two have measured (synthetic) results; one is a study design with a simulated first stage. Do **not** present four as equal: RC4 is a method note.

| # | Contribution | What exists | Evidence class | Strength |
|---|---|---|---|---|
| RC3 | Write-safety containment (the lifecycle plus its test) | 0 violations in 56 distinct cases, 4 invariants | Synthetic, scripted providers | **Strongest**: design is deterministic and the test is reproducible |
| RC2 | Layer attribution from payload-free telemetry | 18/25 frozen v1; 21/25 revised v2 with 4 abstentions | Synthetic, scripted providers | **Moderate**: v2 was written after seeing v1 errors |
| RC1 | Confirmation strictness trade-off | Stage 1 simulation (900 trials per rule); stage 2 not run | Simulated text faults | **Preliminary**: a result about a simulator, not speech |
| RC4 | pass^k reliability | Estimator + 7 loopback attempts (2 passed) | Live-provider loopback, not PSTN | **Method note**, n=7 |

## Per contribution

### RC3 Write-safety containment
- **Claim (defensible):** in a booking dialogue run through the real call session with scripted providers, injecting each of eight fault types at each turn produced no duplicate write, no write stuck in `executing`, no booking without a committed action and no booking without a confirmation turn, across 56 distinct cases.
- **Evidence:** `scripts/run_fault_matrix.py`, `data/research/fault_matrix.json`, `tests/test_failure_attribution.py`; plus the lifecycle tests (`tests/test_failure_scenarios.py`, `tests/test_sales_tools.py`) and, since OV-078/081, `tests/test_appointments.py` and `tests/test_clinic_call_e2e.py` for the appointment tools.
- **Strongest attack:** "You injected the faults yourself into fakes, so you only tested what you thought of." Also: "168 runs but all repeats are identical, so the effective sample is 56."
- **Answer:** agree on both; say 56 distinct cases, not 168. The claim is containment of single-layer faults we can name, not safety under arbitrary provider behaviour. The honest finding is a **user-visible gap**: if speech output fails after a confirmed write, the booking stands and the caller is not told (4 cases).
- **Gap closed in part (R2, OV-083):** the matrix now also runs on the appointment tools (0 violations in 42 distinct cases; the same unannounced-commit gap in 4 cases) and a 15-case hostile-proposal suite with mutation tests all holds. Remaining: these are our own attacks and our own fault injection; no real-model adversary, no concurrency study, no real telephony.
- **Do not say:** "safe", "secure", "production-ready", "no unsafe commits in general".

### RC2 Layer attribution
- **Claim (defensible):** a fixed rule set over numeric and categorical per-call metrics (no transcripts, audio or tool arguments) named the failing layer in 18 of 25 injected cases (frozen before the first run), and a revised rule set named 21 of 25 with 4 abstentions and no wrong answers.
- **Strongest attack:** "v2 was tuned on the same failures it is scored on." That is true: v2 is **post hoc**. Dialogue B changes turn position and length, not fault mechanism, so it is not independent validation.
- **Answer:** report v1 as the pre-registered result and v2 as an error analysis that produced a better rule set and an explicit abstain class; state that v2 is untested on new faults. The Wilson interval for 21/25 is 65-94%, so do not call it "84% accurate" without the interval.
- **Transfer result (R2):** with the rules untouched, v1 scored 28/36 and v2 30/36 with 6 abstentions and 0 wrong on the clinic tools. That supports v2 not being overfitted to the sales tool names, but it is the same eight fault mechanisms, so it is not a test on new fault types.
- **Still open:** a held-out set of new fault types (for example slow STT, partial transcripts, tool timeouts) run once with the rules frozen.
- **Do not say:** compares favourably with SuperBryn, tau-Voice or EVA-Bench (no comparison was made).

### RC1 Confirmation strictness trade-off
- **Claim (defensible):** in a simulation of text-level recognition faults (seed 20261210, 50 trials per condition), exact-phrase and fuzzy rules committed 0 of 900 unsafe cases, an intent-style rule committed 11.1-13.1% of 900, and the exact-phrase rule rejected 70-90% of genuine affirmations. So strictness buys safety at a large usability cost.
- **Strongest attack:** "A simulator of your own making says nothing about speech." Correct.
- **Answer:** the contribution is the **protocol and instrument** (four interchangeable rules, a corpus, an analysis script) plus a directional first result. The recorded-audio stage (three speakers, labelled, through real recognition) is what would make it a speech result; it is blocked on recordings, guide sign-off and spend approval.
- **R3 result (OV-084):** with appointment-style slot content, a confirmation that must restate the booking cut simulated unsafe commits from 30.5% (intent rule) to 1.8% (echo of any fact) and 0% (doctor and time) at word error 0.2, but rejects every bare "yes". Part of the gain is a conflict check alone (14.6%) that keeps bare "yes" working. Still simulated, hand-written corpus, repeated trials are not independent; still a hypothesis until recordings exist.
- **Do not say:** "real or telephone speech", "users prefer", any number from this stage as a recognition accuracy.

### RC4 Reliability (pass^k)
- **Claim:** an unbiased pass^k estimator is implemented and tested; applied once to 7 recorded loopback attempts (2 passed) it gives pass^1 0.29, pass^2 0.05, pass^3 0.
- **Strongest attack:** "n=7." Yes; it is an illustration of the metric, not an estimate of the system.
- **Use:** one sentence in the paper and one table row. Do not list it as a headline contribution.

## Candidate additions, and what to do with them

| Candidate | Honest status | Recommendation |
|---|---|---|
| **Server-resolved selection and identity** (writes use only ids the server offered; caller-ID reference overrides anything the model or caller supplies) | Built (OV-078, OV-081) and unit/integration tested; no adversarial evaluation | Fold into RC3 as a design property. Add the hostile-proposal cases in R2 so it has measured evidence. Do not claim it as separate novelty: it is an engineering control. |
| **H-clinic: content-bearing confirmation lowers unsafe commits** | Hypothesis; policy P4 exists; no data | R3 done (OV-084): supported in simulation, with a 100% rejection of bare "yes" as the cost. Keep the word "hypothesis" until recordings exist. |
| **Clinic niche as the application** | Positioning plus working tools on synthetic data | Present as the target application, not a contribution. |

## What to say when asked "what is novel?"
Be modest and specific: the combination of (a) an explicit write lifecycle whose safety is checked by deliberate fault injection at every turn, and (b) failure attribution that uses no caller content. Related systems exist for evaluating voice agents; this work has not been compared with them, and the base paper is not in the repository, so no superiority claim is possible.

## Plan for the next steps
1. **R2 (no spend):** extend the fault matrix to the clinic tools, add hostile-proposal cases (forged and cross-tenant ids, foreign patient reference), score the frozen v2 rules on the new fault types without editing them, report counts with intervals.
2. **R3 (no spend):** simulate H-clinic with slot-content confirmations using the existing experiment harness; report as simulated.
3. **Then** update Paper 1 (RC wording, the appointment results as a separate evidence row), the deck and the evaluator summary from this map.
4. **Not started, needs you:** recordings for stage 2, guide sign-off, labelers, spend approval; a real clinic call on the Vobiz number (cost estimate first).
