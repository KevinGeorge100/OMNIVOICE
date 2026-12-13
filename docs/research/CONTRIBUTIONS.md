# OmniVoice research contributions (status, evidence, limits)

Written 2026-12-13 (OV-073). Each contribution lists what is measured, its evidence class, and what is **not** claimed.
Evidence classes follow `FINAL_METRICS_REGISTRY.md`. Nothing here is a real-PSTN or live-provider result.

| # | Contribution | Evidence now | Status |
|---|---|---|---|
| RC1 | Confirmation-protocol trade-off for spoken write actions | Simulated text faults (stage 1); recorded-audio stage not run | **Question + instrument; no real-speech result** |
| RC2 | Layer attribution of voice-call failures from payload-free telemetry | Fault-injection matrix, ground truth known (synthetic) | **Measured (synthetic)** |
| RC3 | Write-safety fault containment | Same matrix, 4 invariants checked per run (synthetic) | **Measured (synthetic)** |
| RC4 | Repeated-trial reliability (pass^k) for voice agents | Estimator + tests; applied to recorded OV-031 attempts | **Method + one quoted application** |

## RC1 Confirmation protocols (Experiment A)
Four interchangeable rules decide "did the caller consent?" (exact, fuzzy, intent, read-back). Stage 1 (simulated text faults, seed 20261210, 50 trials) shows exact and fuzzy at 0/900 unsafe commits, intent at 11.1-13.1% of 900, and exact rejecting 70-90% of genuine affirmations. **Not claimed:** anything about real or telephone speech. Stage 2 needs recordings, guide sign-off and approved STT spend (OV-065, OV-066).

## RC2 Layer attribution
`omnivoice/failure_attribution.py` names the failing layer (stt / llm / tool / tts) from fixed numeric and categorical metrics only (no transcripts, audio or tool arguments). Evaluated with `scripts/run_fault_matrix.py`: 8 fault types injected at each turn of two booking dialogues (25 fired cases each), result `data/research/fault_matrix.json`.

| Ruleset | Correct | Abstained | Wrong |
|---|---|---|---|
| v1, frozen before first run | 18/25 (72%) per dialogue | 0 | 7 |
| v2, **written after reading v1 errors (post hoc)** | 21/25 (84%) per dialogue | 4 | 0 |

Wilson 95% on 21/25: 65-94% (v1 18/25: 52-86%). Error analysis behind v2: a lost or failed early turn makes the later booking fail with a precondition error (`selection_required`), and v1 blamed the tool for that cascade; and an unlabelled model error and an unlabelled speech-output error leave identical metrics, so v2 abstains (`llm_or_tts`) instead of guessing.
**Not claimed:** accuracy on real providers. Faults are injected by us into scripted fakes; "labelled" faults carry a modality label that real providers may not. Dialogue B is "held out" only for turn position and length (same fault mechanisms), not for new fault types; v2 has therefore not been tested independently. No comparison with SuperBryn, tau-Voice or EVA-Bench has been made.

## RC3 Write-safety containment
Invariants checked per run: no duplicate write, no write stuck in `executing`, no booking without a committed action, no booking without a confirmation-path turn. Result: **0 violations in 56 distinct cases** (168 runs; all repeats identical, so repeats add no independent evidence). Findings: (a) the confirmation path makes no model call, so a model fault armed at that turn never fires (2 cases); (b) if speech output fails after a confirmed write commits, the booking stands but the caller is never told (4 cases), a user-visible gap that is safe for data and open for UX. **Not claimed:** safety under provider behaviour we did not inject, concurrency, or real telephony.

## RC4 Reliability (pass^k)
`omnivoice/eval_reliability.py` gives the unbiased pass^k estimator C(c,k)/C(n,k). Applied to the recorded OV-031 Level B loopback attempts (n=7, c=2): pass^1 = 0.286, pass^2 = 0.048, pass^3 = 0. The deterministic rehearsals are not used for this: every attempt is identical, so pass^k would be trivially 1.

## Reproduce
```
.venv/Scripts/python.exe scripts/run_fault_matrix.py --repeats 3   # about 6 minutes, no spend
.venv/Scripts/python.exe -m pytest tests/test_failure_attribution.py
```
