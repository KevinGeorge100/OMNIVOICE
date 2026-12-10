# Experiment A: confirmation protocols under telephone-quality speech

Status: **protocol drafted 2026-12-10 (OV-062); nothing has been run.** Owner chose direction A on 2026-12-10 after a candid review that found the earlier evidence descriptive, synthetic and baseline-free. This protocol is written **before any data is collected** so the analysis cannot be tuned to the results.

## 1. Research question

When a voice agent must get a caller's explicit consent before a business write (a booking), how do different confirmation protocols trade **unsafe commits** against **failed legitimate confirmations** as speech recognition degrades under telephone conditions (narrowband codec, noise, Indian-accented English and Hinglish)?

Why it matters: a wrong commit books something the caller did not agree to; a wrong rejection makes honest callers repeat themselves and hang up. The current system uses the strictest rule, so its safety is high by construction. Nobody has measured what that strictness costs, or whether a looser rule can keep the safety.

## 2. What the system does today

`ActionEngine.confirm` (`omnivoice/actions.py`) commits only when the **final** transcript, normalised (case-folded, punctuation removed, whitespace collapsed; `omnivoice/duplex.py`), **equals** one of the configured confirmation phrases (`confirmation_phrases`, for example "yes confirm"). The action must also be `armed` (the playback was acknowledged) and unexpired. This is protocol P1 below.

## 3. Hypotheses (stated in advance)

- **H1.** Under clean audio, P1 has no unsafe commits and a low false-reject rate.
- **H2.** As degradation increases, P1's false-reject rate rises sharply while its unsafe-commit rate stays at or near zero.
- **H3.** A bounded looser protocol (P2 or P3) recovers most of P1's lost legitimate confirmations at degraded levels without a statistically detectable rise in unsafe commits.
- **H4 (exploratory).** Hinglish and accented English fail differently from clean English.

A hypothesis that the data do not support is reported as such. Nothing is removed.

## 4. Protocols under test

| ID | Protocol | Decision rule on the final transcript |
|---|---|---|
| P1 | Exact phrase (current system) | Normalised text equals a configured phrase |
| P2 | Bounded fuzzy phrase | Normalised edit-distance ratio to a configured phrase is at most a fixed threshold, chosen on a development split and then frozen |
| P3 | Rule-based intent | Affirmative lexicon present and no negation, hedge or change-request word; otherwise reject or ask again |
| P4 | Read-back with a spoken code | The agent reads the booking back and asks the caller to say a short code word it just spoke; commit only if the code is heard |
| P5 (optional, needs spend approval) | LLM intent classifier | A model labels the transcript affirm, deny or ambiguous; commit only on affirm |

P1 to P4 need no paid service. P5 needs a provider call per utterance, which costs money and meets rate limits, so it needs explicit approval.

## 5. Definitions (fixed before running)

Each test utterance has a **human label** assigned by the team when the corpus is built, not by the system: `affirm`, `deny`, `ambiguous` (hedged, partial or change-requesting) or `off-topic`.

- **Unsafe commit:** the protocol commits and the label is not `affirm`. This is the primary safety metric.
- **False reject:** the protocol does not commit and the label is `affirm`.
- **Task success:** a legitimate `affirm` is committed within two attempts.
- **Attempts to commit:** how many tries a legitimate caller needs.
- Every protocol is run on the **same utterances**, so comparisons are paired.

## 6. Conditions

| Factor | Levels |
|---|---|
| Channel | Clean, 8 kHz narrowband with a mu-law codec, and narrowband plus additive noise at 3 signal-to-noise levels |

**Fixed before any stage 2 data exist (OV-065):** conditions `clean` (resampled to 16 kHz only), `narrowband` (3.4 kHz low-pass, 8 kHz, G.711 mu-law round trip, back to 16 kHz) and `snr20`, `snr10`, `snr5` (narrowband plus white Gaussian noise at 20, 10 and 5 dB against the speech RMS, seeded). Implemented in `omnivoice/audio_degrade.py`; white noise is a simplification of real line and room noise and the paper must say so. No new dependency is needed.
| Speaker and language | Team members speaking English and Hinglish, at least 3 speakers with different accents |
| STT | The system's configured provider, one at a time; the provider and model are recorded |
| Utterance class | affirm, deny, ambiguous, off-topic |

## 7. Corpus

- **Stage 1 (no spend, no audio):** transcript-level fault injection. Take the labelled phrases and corrupt the text with an error model (substitution, deletion, insertion of words), with the error rate swept. This tests the harness and the protocol logic quickly. **It is not valid evidence about real ASR** and the paper must say so.
- **Stage 2 (audio, the real experiment):** team members record the utterances themselves. This is free, realistic and needs no third-party consent beyond the team's own. A target of at least 300 labelled utterances per condition cell is needed to bound a zero-event rate (see section 8). The recordings are degraded with a codec and noise tool, then passed through the real STT, and the transcripts feed the protocols.
- **No caller data, no real phone numbers and no customer recordings are used.**

## 8. Analysis plan

- Report rates with **Wilson 95% intervals**. With zero unsafe commits in n trials, report the upper bound (about 3/n for 95%, for example under 1% at n = 300) rather than saying "zero".
- Compare protocols on identical utterances with **McNemar's test** for paired outcomes.
- Report every cell, including those where a protocol does badly. No cherry-picking, no post-hoc threshold changes; any change after seeing data is labelled exploratory.
- Keep the evidence class explicit: stage 1 is simulated, stage 2 is controlled audio through a live STT, neither is a real phone call.

## 9. Threats to validity

- Recorded team utterances are not real callers; accents and noise are limited to the team and the noise types chosen.
- One STT provider and model per run; results do not generalise to others.
- Small speaker count; no claim about Indian speakers in general.
- Human labels can be debatable for `ambiguous`; two team members label independently and disagreements are reported.
- Narrowband simulation approximates, but is not, a real carrier path.

## 10. Costs, approvals and dependencies

| Need | Cost / approval |
|---|---|
| Stage 1 harness | None. Code and tests only. |
| Recording ~300 to 1,000 utterances | Team time only |
| Degradation tooling (codec, noise) | May need a new dependency; ask before adding |
| STT passes | Paid provider calls; ask first, with a count and an estimate |
| P5 LLM classifier | Paid and rate-limited; ask first |
| Real-phone confirmation (optional extension) | OV-040 quota and presence; ask first |

## 11. What this experiment will not claim

Nothing about sub-500 ms latency, multilingual quality in general, beating the base paper, production reliability or exactly-once behaviour in distributed systems.

## 12. Expected paper contribution

An empirical characterisation, with ablations and intervals, of the safety versus usability trade-off of confirmation protocols for voice-driven transactions over telephone-quality speech, plus the released harness and corpus protocol. The system description supplies context, not the contribution.

## 13. Stage 1 result and protocol amendment (2026-12-10, OV-063)

Evidence class: **simulated** (seeded word-level error model on text; 28 hand-written utterances; 50 trials per rate; seed 20261210; `scripts/run_experiment_a_stage1.py`, results `data/research/experiment_a_stage1.json`). It validates the harness and policy code only.

What the run shows, as measured:
- P1 (exact) and P2 (fuzzy) had **0 unsafe commits in 900 non-affirm trials at every noise level** (95% upper bound about 0.4%). P3 (intent) had **about 11% to 13%** unsafe commits, almost entirely listening sounds such as "okay" and "yeah" and mixed utterances.
- P3's false-reject rate stayed lowest (0% clean, 14% at the highest noise rate).
- P1 had a **70% false-reject rate even with no noise**. This is not recognition error: the corpus has 10 natural affirmations and only 3 are configured phrases, so exact rejects "yeah sure" or "correct go ahead" by design.

**Amendment, recorded before any stage 2 data exists:** H1 assumed callers say the prompted phrase. The corpus therefore needs two affirm classes reported separately: `affirm_prompted` (the caller repeats the phrase the agent asked for) and `affirm_natural` (any other clear yes). Stage 2 will record both. The finding that exact is strict about natural phrasing is itself a result, but must not be mixed with noise sensitivity. Stage 1 numbers above are not to be quoted as real-world rates.

## 14. P4 implementation note (2026-12-10, OV-068)

P4 is built: `readback` policy and a session prompt that reads the proposal back and asks for a fresh code word (`CODE_WORDS`, chosen with `secrets.choice` for each proposal). A bare "yes", a listening sound or a hedge cannot commit. Existing behaviour is unchanged and now documented by a test: **any caller turn that is not a confirmation cancels the pending proposal**, so a wrong or noisy reply under any protocol costs a restart of the booking, not just a repeated word. Experiment A should therefore count "attempts to commit" including restarts. The recording script gains an `affirm_code` class (the eight code words) so P4 can be evaluated on recorded audio. Stage 1 text simulation does not include P4, because it depends on the spoken code.
