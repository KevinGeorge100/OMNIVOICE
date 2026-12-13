# 05 — Research and Evidence

Authoritative sources: `docs/research/FINAL_METRICS_REGISTRY.md` (denominators and valid/misleading claims), `FINAL_EVIDENCE_INDEX.md`, `FINAL_RESEARCH_CONCLUSION.md`, `FINAL_CONTRIBUTION_MATRIX.md`, per-experiment reports, and retained artifacts in `data/research/` (tracked subset only; `data/*` is otherwise git-ignored). Numbers below are copied from the registry, not re-measured. **No new measurement was made for this handoff** other than the 340-test pytest run and ruff.

## Evidence classes (never merge)
| Class | Meaning | Examples |
|---|---|---|
| A. Physical PSTN | Real handset/carrier call | OV-005 (3 Exotel calls, historical); Vobiz first call 2026-10-26 |
| B. Live gateway harness | Local gateway with live providers, Exotel-shaped media, no carrier | OV-006 benchmark; OV-023/024 validation |
| C. Live-provider local loopback | Voice pipeline with real Gnani/Groq locally | OV-031 Level B (7 retained attempts) |
| D. Live-model proposal-only synthetic | Real Groq model, first tool proposal, no execution | OV-030 (76 cases) |
| E. Deterministic/scripted | Fake providers, temp SQLite | OV-011B 25 cases; OV-031 Level A 12 scenarios; pytest |
| F. Planned/unverified | — | Railway, multilingual quality, repeatability, Twilio PSTN |

## Headline results (with scope)
- **OV-006** (class B; STT endpoint synthetically offset +120 ms; n=56 turns, 6 sessions): server turnaround P50/P95 774.76/1466.88 ms; LLM TTFT P50/P95 616.00/1249.76 ms (n=36); TTS TTFA P50/P95 218.35/338.82 ms; RAG P50 0.64 ms; FAQ-subset turnaround P50 261.12 ms (P95 2104.45). **Not** mouth-to-ear, not PSTN, not sub-500 ms. Source CSV/DB for OV-006 not tracked in the repo, so values cannot be independently recomputed.
- **OV-011B** (class E): 25/25 expected outcomes; 0 unsafe commits, 0 duplicate executions; confirmed write success 4/6 (rest safe stale/race failures).
- **OV-030** (class D): 76 cases; system routing 60/76 (78.95%); conditional 60/69 (86.96%); write proposal correct 15/24; 0 hallucinated tools; 7 provider rate-limit failures counted as failures. Model: `openai/gpt-oss-20b`.
- **OV-031** (class E + C): 12/12 deterministic scenarios; 7 retained live-provider loopback attempts; one later 20/20 loopback run with one confirmed booking (PROJECT_STATUS, 2026-10-17 smoke).
- **Vobiz first call** (class A, one call, 2026-10-26 12:48:49–12:49:30 IST): greeting audible, one overview answer, 2 turns, 1 barge-in event, 0 errors, 0 business actions; CDR answered, 39 billed s, normal caller hangup. Operator noted stuttering/unnatural tone. "Hello" recognition and "What languages do you support?" **not** verified. A preceding failed attempt exists (see the evidence file).
- **OV-005** (class A, historical): 3 Exotel handset calls; ADR-001 outcome 0 false interruptions in call #3. Must stay labelled historical and must not be used as evidence for current-build behaviour.
- OV-023/024: gateway-validated; PSTN re-validation deferred.

## Evidence that does NOT exist (do not claim)
Real-PSTN business-action/booking; repeatable multi-call reliability; mouth-to-ear latency; Railway-hosted behaviour; multilingual speech quality beyond interface mappings; Vobiz outbound; Twilio live PSTN; load/concurrency on PSTN; backups/rollback drills. The external base paper referenced by the research is not in the repo.

## Test baseline discrepancy
PROJECT_STATUS (OV-033) records 279 tests, browser E2E 20/20, release gate 6/6. During handoff, pytest on the current working tree collected and passed 340 tests; browser E2E and verify-dod were not rerun. Later gate runs are recorded in `docs/process/ITERATION_PLAN.md` (417 passed on 2026-12-05). Do not merge the counts into one history.

## Open research items (from docs)
Unresolved sanitized Groq `protocol`/`exhausted` slot-stage event; ambiguous follow-up label adjudication; naturalness/multilingual measurement; provider variability.

## Update 2026-12-13 (contributions and evidence classes)
See `docs/research/CONTRIBUTIONS.md`. RC1 confirmation trade-off: simulated stage 1 only. RC2 layer attribution and RC3 write-safety containment: synthetic fault-injection matrix (`data/research/fault_matrix.json`; v1 rules fixed in advance 18/25, v2 rules post hoc 21/25 with 4 abstentions; 0 write-safety violations in 56 cases). RC4 pass^k: estimator plus the quoted OV-031 Level B attempts (2 of 7). None of these is a real-PSTN or live-provider result; the held-out dialogue varies turn position only.
