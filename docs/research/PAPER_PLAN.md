# Research paper plan (OV-058)

Status: **direction A chosen by the owner 2026-12-10.** Nothing here has been written or submitted. College requirement (Interim Review 1, 7 to 18 Dec 2026): "Preparation of Research paper and submission in a Scopus indexed journal or IEEE conference."

## 1. Two papers, one direction

A candid review on 2026-12-10 found the existing evidence descriptive: synthetic prompts, one model configuration, no baselines, no confidence intervals, a missed latency target, and a base paper missing from the repository. The owner chose **direction A**: keep the product and make the paper an empirical study of one measurable question.

| Paper | Purpose | Content | Target date |
|---|---|---|---|
| **Paper 1 (short system paper)** | Meets the Interim Review 1 requirement honestly | System description plus the existing evidence table in section 3, with every limitation stated. No claim of novelty beyond the design. | Submit by 18 Dec 2026 |
| **Paper 2 (the research paper)** | The contribution worth publishing | **Confirmation protocols for voice-driven transactions under telephone-quality speech**, from `EXPERIMENT_A_CONFIRMATION_PROTOCOL.md` | Experiments Jan to Feb 2027; draft before the 5 Mar report; venue deadline TBD (IEEE ASLI 2027 closes 21 Apr 2027) |

**Paper 2 working title:** *How Strict Should a Voice Agent Be? Confirmation Protocols for Voice-Driven Transactions Under Telephone-Quality Speech.*

**Paper 2 question:** how do exact-phrase, fuzzy, rule-based-intent and read-back confirmation protocols trade unsafe commits against failed legitimate confirmations as speech recognition degrades (narrowband, noise, accented English, Hinglish)?

**Not claimed in either paper** (`FINAL_RESEARCH_CONCLUSION.md` section 9 and `FINAL_METRICS_REGISTRY.md`): sub-500 ms over PSTN; superiority over the base paper; universal exactly-once; multilingual phone quality; a complete physical-PSTN latency distribution.

## 2. Contributions to state

**Paper 2:**
1. An empirical comparison of confirmation protocols across degradation levels, with paired statistics and Wilson intervals (protocol in `EXPERIMENT_A_CONFIRMATION_PROTOCOL.md`).
2. A labelled utterance corpus design and an open harness that reproduces every cell.
3. Evidence that separates simulated, controlled-audio and real-call results.

**Paper 1 (context only, not claimed as novel):** the architecture (carrier WebSockets, Silero VAD with FlexDuo turn states, STT, retrieval, Groq generation, streaming TTS, `ToolRegistry`, `ActionEngine`) and the four-class evidence method.

## 3. Evidence that exists today (quoted from the registry; not re-run)

| Result | Value | Evidence class |
|---|---|---|
| Deterministic sales orchestration (OV-011B) | 25/25 expected outcomes, 0 unsafe commits, 0 duplicate bookings; confirmed write success 4/6 (stale or race cases fail safely) | Scripted, local SQLite |
| Live Groq first-proposal routing (OV-030) | 60/76 system routing, 60/69 conditional; 33/48 required-tool choices correct at system level; 7 rate-limit failures and 9 missed-tool responses retained | Live provider, synthetic prompts |
| Scripted multi-step workflows (OV-030) | 8/8 | Scripted |
| Voice rehearsal Level A (OV-031) | 12/12 | Deterministic session |
| Voice rehearsal Level B (OV-031) | 7 attempts, 5 failed, 2 passed; attempt 7 passed 20/20 checks; one booking only after verbal confirmation in both passes | Live-provider carrier loopback, not PSTN |
| Gateway latency (OV-006) | final transcript to first outbound audio P50 774.76 ms, P95 1466.88 ms, 56 turns | Live gateway harness with a synthetic 120 ms offset |
| FAQ-subset server turnaround (OV-006) | P50 261.12 ms, P95 2104.45 ms, 18 turns | Same harness |
| Historical handset calls (OV-005) | earlier conversation and barge-in path verified | Real PSTN (Exotel), older code |
| Vobiz controlled call | one real call on 2026-10-26 | Real PSTN (single call) |

Failed attempts stay in the paper; failures are part of the result.

## 4. Gaps that would make the paper stronger (each needs the owner)

| Gap | How to close it | Cost / access |
|---|---|---|
| No physical-PSTN latency distribution | A series of real Vobiz calls with timestamps (OV-040) | Vobiz quota, owner present |
| No real acoustic barge-in or noise measurement | OV-007 | Same |
| No multilingual phone result | OV-008 for the agreed languages only | Same |
| Base paper not in the repository | Owner supplies the title and authors; cite it properly | None |
| No real-caller task-completion rate | A small, consented pilot with real callers (optional) | Time, consent forms |

Do not run these without the owner's go-ahead; live calls cost money.

## 5. Paper 2 outline (IEEE conference format, 6 to 8 pages)

1. Abstract and keywords
2. Introduction: the cost of wrong commits and wrong rejections on phone lines
3. Related work: dialogue confirmation strategies, ASR error robustness, safe tool use by LLM agents (sources still to be collected; none are cited yet)
4. System and threat model: where confirmation sits in the call flow (`ActionEngine`, arming, expiry)
5. Protocols P1 to P5 and the decision rules
6. Experimental method: corpus, labels, degradation levels, metrics, statistics (from the protocol document)
7. Results with intervals, including cells where a protocol does badly
8. Discussion, limitations and threats to validity
9. Conclusion and future work
10. References

Paper 1 keeps the earlier outline: architecture, action state machine, evaluation method, the section 3 table, limitations.

## 6. Venue options, with what was actually checked (2026-12-10)

| Venue | Checked facts | Fit |
|---|---|---|
| IEEE ICASSP 2027 | Full paper deadline 23 Sep 2026 (closed) | Too late |
| IEEE ASLI 2027 (Singapore, 30 Nov to 4 Dec 2027) | Paper deadline 21 Apr 2027 | Topic fits; too late for Review 1 and for the report, so a possible later submission only |
| IEEE Access (journal, rolling) | Open access; APC listed as USD 2,160 plus taxes; its own page states an average of about 4 weeks from submission to a decision | Rolling submission is the only verified option that fits the 18 Dec date, but the fee must be paid by someone and the editors decide acceptance |
| An Indian IEEE-sponsored conference with a deadline in Dec 2026 to Feb 2027 | **Not verified.** The searches did not return a suitable one with confirmed dates | Ask the guide for the college's list of approved venues |

Whether the college counts a submitted manuscript or requires acceptance is **UNKNOWN**; ask the guide. Verify Scopus indexing of any chosen venue yourself on the Scopus source list before submitting. A journal or conference that is not on the Scopus list does not satisfy the requirement.

## 7. Schedule (agile; re-planned each sprint)

| When | Step |
|---|---|
| Thu 10 Dec | Owner confirms with the guide the venue for Paper 1, what counts as submitted, and the base paper reference |
| Fri 11 to Mon 14 Dec | Paper 1 draft v1 from the section 3 evidence only |
| Tue 15 to Thu 17 Dec | Guide review, number check against the registry, format, similarity check |
| **Fri 18 Dec** | **Submit Paper 1** |
| 10 Dec to early Jan | Experiment A stage 1 harness (no spend), protocol sign-off by the guide |
| Jan | Record the utterance corpus; approve and run the audio degradation and STT passes (needs spend approval) |
| Early Feb | Analysis, figures, Paper 2 draft |
| By 5 Mar | Results in the project report; Paper 2 submitted to a venue the guide approves (ASLI 2027 deadline: 21 Apr 2027) |

## 8. Writing rules

- Every number is copied from `docs/research/FINAL_METRICS_REGISTRY.md` with its evidence class and denominator.
- No result is invented, rounded favourably or pooled across different denominators.
- The owner and the guide are the authors; Claude drafts and checks, and the owner confirms the final text and takes responsibility for it. Check the venue's rules on AI-assisted writing and disclose use as the venue requires.
