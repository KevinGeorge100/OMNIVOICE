# Paper 1, draft v1 (short system paper)

Status: **working draft 2026-12-10 for the owner and guide. Not reviewed, not submitted.** Every number is quoted from `docs/research/FINAL_METRICS_REGISTRY.md` and was not re-run for this draft. Items marked **[UNKNOWN]** or **[OWNER]** must be filled by the authors. Authors are the owner and the guide; this text was drafted with an AI assistant, which must be disclosed under the chosen venue's policy.

Format note: plain Markdown now; to be converted to the venue's IEEE template once the venue is fixed.

---

## Title

**OmniVoice: A Confirmation-Gated Voice Receptionist for Telephone Calls, and an Honest Account of What Has and Has Not Been Measured**

*(Working title. Alternative: "Design and Preliminary Evaluation of a Telephony-First Streaming Voice Agent with Confirmation-Gated Business Actions.")*

## Abstract

Small service businesses lose leads when phone calls go unanswered, and voice agents that answer them risk making commitments the caller did not agree to. We describe OmniVoice, a telephony-first streaming voice agent that answers questions from approved business knowledge, qualifies callers, and performs writes such as booking an appointment only through an action engine that requires an exact, final, spoken confirmation after the proposal has been played to the caller. We report the design and a preliminary evaluation whose evidence classes are kept separate: scripted local tests, live-provider tests on synthetic prompts, a live-provider carrier loopback, a gateway latency harness, and a single real call. In scripted tests the confirmation gate produced 0 unsafe commits and 0 duplicate bookings across 25 expected outcomes. With a live language model, first-proposal tool routing was correct in 60 of 76 system-level cases and the required tool was chosen in 33 of 48. Gateway latency from final transcript to first audio was 775 ms median and 1467 ms at the 95th percentile over 56 turns; our sub-500 ms design target was **not** achieved. We state what is not shown: no latency distribution over real phone calls, no multilingual result, no real-caller task completion rate. We close with the experiment we are running next: how strict a confirmation protocol should be under telephone-quality speech.

**Keywords:** voice agent, telephony, speech recognition, confirmation, tool use, safety, evaluation.

## 1. Introduction

Businesses such as clinics, coaching centres and real-estate offices receive high-intent calls they cannot always answer. An automatic receptionist can recover those calls, but a phone is a constrained channel: audio is narrowband, speech recognition makes errors, callers interrupt, and a wrong action (a booking the caller did not accept) is costly and hard to undo. Our goal is a receptionist that answers from approved knowledge, offers only valid options, and commits a write only with the caller's explicit consent.

Contributions of this report:
1. A system design that places every business write behind a staged, playback-armed, spoken-confirmation state machine with conditional, once-only commit.
2. A preliminary evaluation that reports failures and keeps evidence classes apart, so that no result is presented as stronger than its source.
3. An explicit list of unmeasured claims and a plan for the experiment that addresses the central safety question.

We do not claim novelty of the individual components (voice activity detection, streaming recognition, retrieval, tool calling); the contribution is the integration, the gate and the evaluation discipline. **[OWNER]** Position against the base paper and related systems once the base paper is identified (see section 7).

## 2. Related work

**[UNKNOWN]** To be written from verified citations. Topics: cascaded versus end-to-end spoken dialogue systems; full-duplex and turn-taking models; telephone-speech recognition robustness; confirmation strategies in spoken dialogue (explicit versus implicit); safe tool use by language-model agents. No source is cited in this draft because none has been verified yet. The base paper must be supplied by the owner.

## 3. System design

OmniVoice is a single-worker Python service (FastAPI) with an operations console. A call proceeds as follows.

- **Transport.** Carrier media arrives over WebSockets. Audio is decoded and, for the PSTN path, treated as 8 kHz telephone speech.
- **Turn taking.** A voice-activity detector and a small turn-state machine (idle, listen, speaking) decide when the caller has spoken and when the caller interrupts the agent; backchannels such as "mm hmm" do not cancel playback.
- **Understanding.** A configured speech-to-text provider returns partial and final transcripts. Approved FAQ answers are retrieved first; otherwise a language model proposes a reply or a tool call.
- **Speech output.** Replies are segmented and synthesised as a stream so playback can start before the full reply exists.
- **Actions.** Read tools run directly. A write tool is never executed by the model. The model may only stage it.

### 3.1 The action state machine

A write is staged with a human-readable summary; the summary is spoken to the caller; only when that playback is acknowledged is the action armed; and only a **final** transcript that satisfies the confirmation policy while the action is armed and unexpired can commit it. Commit claims the action with a conditional database update, so concurrent or repeated confirmations execute at most once locally; uniqueness constraints protect the booking itself. Cancel, interruption and expiry return the action to a non-committable state. The default policy accepts a transcript only if, after normalisation (case, punctuation, whitespace), it equals a configured phrase such as "yes confirm". This is the strictest rule we could state, chosen so that the first release errs towards refusal.

### 3.2 Operations and audit

A console shows calls, bookings, action status and an audit trail. Roles (owner, admin, operator, read-only) restrict who can change settings. Administrative changes and sensitive reads are recorded in an audit log. *(This part is engineering context, not a research claim.)*

## 4. Evaluation method

Results are reported by **evidence class**, never merged:
- *Scripted/local*: deterministic tests against a local database.
- *Live provider, synthetic prompts*: a real language-model provider on a fixed prompt set.
- *Live-provider carrier loopback*: real providers over a simulated carrier path; not the public telephone network.
- *Gateway harness*: timing of the live service under a harness with a synthetic 120 ms offset.
- *Real PSTN*: actual phone calls.

Failed runs are retained and reported.

## 5. Results (as recorded; not re-run for this draft)

| Result | Value | Evidence class |
|---|---|---|
| Deterministic sales orchestration (OV-011B) | 25/25 expected outcomes; 0 unsafe commits; 0 duplicate bookings; confirmed write success 4/6 (stale or race cases fail safely) | Scripted, local |
| First-proposal routing, live model (OV-030) | 60/76 system routing; 60/69 conditional; 33/48 required-tool choices; 7 rate-limit failures and 9 missed-tool responses retained | Live provider, synthetic prompts |
| Scripted multi-step workflows (OV-030) | 8/8 | Scripted |
| Voice rehearsal, deterministic (OV-031 Level A) | 12/12 | Deterministic session |
| Voice rehearsal, live providers (OV-031 Level B) | 7 attempts, 5 failed, 2 passed; attempt 7 passed 20/20 checks; one booking only after spoken confirmation in both passes | Live-provider carrier loopback, not PSTN |
| Gateway latency, final transcript to first audio (OV-006) | P50 774.76 ms; P95 1466.88 ms; 56 turns | Gateway harness, 120 ms synthetic offset |
| FAQ-subset server turnaround (OV-006) | P50 261.12 ms; P95 2104.45 ms; 18 turns | Same harness |
| Earlier handset calls (OV-005) | conversation and barge-in path verified, older code | Real PSTN |
| Controlled Vobiz call, 2026-10-26 | one real call | Real PSTN, n = 1 |

Observations. The gate held in every scripted case; the 4/6 write success reflects stale-state and race cases that correctly refuse. Routing quality with a live model is moderate (about 79% system-level, 69% for required tools) on synthetic prompts from one configuration, so these numbers describe our prompt set and not general performance. Level B shows that live end-to-end rehearsal is fragile: 5 of 7 attempts failed before one passed. Latency is above the 500 ms target.

## 6. Limitations (stated plainly)

- The sub-500 ms target was **not achieved or established**; measured gateway latency excludes carrier and acoustic delay and uses a synthetic offset.
- There is **no latency distribution over real phone calls**; real PSTN evidence is one controlled call plus older handset checks.
- No multilingual phone-quality claim; no real-caller task-completion rate; no production-readiness claim.
- Prompt sets are synthetic and correlated; one model configuration; no confidence intervals in the numbers above.
- "Exactly once" is shown for the local database only, not for distributed systems.
- We make no claim of superiority over the base paper or any other system.

## 7. Next step: how strict should confirmation be?

The gate's default rule is safe by construction but its cost is unmeasured: callers say "yeah sure" or "correct, go ahead" more often than a configured phrase, and recognition errors under telephone speech can turn a genuine "yes confirm" into a rejection. We have pre-registered an experiment (`docs/research/EXPERIMENT_A_CONFIRMATION_PROTOCOL.md`) comparing exact, fuzzy, rule-based and read-back confirmation on identical utterances across degradation levels, reporting unsafe commits and false rejects with confidence intervals. A first, simulated stage on corrupted text found 0 unsafe commits for the exact and fuzzy rules in 900 non-affirmative trials at every noise level and about 11 to 13 percent for a rule-based intent matcher, which counted listening sounds such as "okay" as agreement; it also showed that the exact rule rejects natural phrasings by design. These numbers are simulated and are **not** evidence about real speech recognition; the recorded-audio stage will be the real test.

## 8. Conclusion

We presented a voice receptionist whose business writes are gated by spoken confirmation, with scripted evidence that the gate prevents unsafe and duplicate commits, and a report of live-provider and latency results that falls short of its latency target. We kept evidence classes apart and listed what is unmeasured. The next work measures the cost of strictness under realistic telephone speech.

## Acknowledgement and disclosure **[OWNER]**

State the guide, institution and any support. State that an AI assistant helped draft and check this text, according to the venue's policy.

## References

**[UNKNOWN]** None verified yet. Needed: the base paper (title, authors, venue, year), speech-recognition and turn-taking sources, and a confirmation-strategy source.

---

## Draft notes for the owner (delete before submission)

1. **Venue and counting:** confirm with the guide which venue, and whether "submitted" suffices for Interim Review 1. Scopus indexing must be verified for the exact venue by the authors.
2. **Fit risk:** this is a system and evaluation report with a clear limitations section; it is honest, not strong. It meets the "prepared and submitted" requirement; it is unlikely to be a top-tier paper by itself. Paper 2 (Experiment A) is the stronger contribution.
3. **Similarity and AI-use rules** differ by venue; check them before submitting.
4. **Numbers:** re-verify each against `FINAL_METRICS_REGISTRY.md` before submission.
5. **Length:** about 4 pages in IEEE two-column format once references and a figure (architecture and action state machine) are added. Figures are not yet made.
