# Research paper plan (OV-058)

Status: **proposed 2026-12-10.** Nothing here has been written or submitted. College requirement (Interim Review 1, 7 to 18 Dec 2026): "Preparation of Research paper and submission in a Scopus indexed journal or IEEE conference."

## 1. Working title and thesis

**Working title:** *Confirmation-Gated Business Actions in a Telephony-First Streaming Voice Agent: Design and Evaluation Under Provider and Carrier Constraints.*

**Thesis the evidence supports** (`docs/research/FINAL_RESEARCH_CONCLUSION.md`): a telephony-first asynchronous voice system can combine grounded answers, full-duplex interruption, bounded model-selected tools and confirmation-gated local business writes, while recording the limits of its latency and reliability evidence.

**What the paper must not claim** (same document, section 9 and `FINAL_METRICS_REGISTRY.md`): sub-500 ms turnaround over PSTN; numerical superiority over the base paper; universal exactly-once semantics; multilingual phone quality; a complete physical-PSTN latency distribution.

## 2. Contributions to state

1. **Architecture:** carrier WebSockets, Silero neural VAD with FlexDuo turn states, STT, FAQ and FAISS retrieval, Groq generation, streaming speech segmentation, TTS and carrier framing, in one single-worker FastAPI service.
2. **Bounded agent loop:** a tenant-scoped `ToolRegistry` that limits what the model may call.
3. **Action safety:** staged, then playback-armed, then exact verbal confirmation, then committed local write; duplicate prevention by a conditional SQLite update and uniqueness constraint (`ActionEngine`).
4. **Honest evaluation method:** four separated evidence classes (real PSTN, live gateway, live-provider loopback, scripted or synthetic) with a metric registry that names what each number does and does not show.
5. **Product-layer security (Phase 2):** four-tier roles, same-origin protection for cookie sessions, atomic audit trail, outbound-call spend recorded before the carrier is called. Evidence: automated tests only.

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

## 5. Paper outline (IEEE conference format, 6 to 8 pages)

1. Abstract and keywords
2. Introduction: the half-duplex delay problem on telephone lines; contribution list
3. Related work: speech-to-speech and cascaded voice agents, turn-taking and barge-in, tool-using LLM agents, safe action execution (sources still to be collected; none are cited yet)
4. System design: media path, VAD and turn states, retrieval, bounded tools
5. Confirmation-gated actions: state machine, exactly-once conditional write, failure scenarios (the six from OV-037)
6. Evaluation method: evidence classes and metric definitions
7. Results: the table in section 3, failures included
8. Limitations and threats to validity (copied in substance from the conclusion document, section 10)
9. Conclusion and future work
10. References

## 6. Venue options, with what was actually checked (2026-12-10)

| Venue | Checked facts | Fit |
|---|---|---|
| IEEE ICASSP 2027 | Full paper deadline 23 Sep 2026 (closed) | Too late |
| IEEE ASLI 2027 (Singapore, 30 Nov to 4 Dec 2027) | Paper deadline 21 Apr 2027 | Topic fits; too late for Review 1 and for the report, so a possible later submission only |
| IEEE Access (journal, rolling) | Open access; APC listed as USD 2,160 plus taxes; its own page states an average of about 4 weeks from submission to a decision | Rolling submission is the only verified option that fits the 18 Dec date, but the fee must be paid by someone and the editors decide acceptance |
| An Indian IEEE-sponsored conference with a deadline in Dec 2026 to Feb 2027 | **Not verified.** The searches did not return a suitable one with confirmed dates | Ask the guide for the college's list of approved venues |

Whether the college counts a submitted manuscript or requires acceptance is **UNKNOWN**; ask the guide. Verify Scopus indexing of any chosen venue yourself on the Scopus source list before submitting. A journal or conference that is not on the Scopus list does not satisfy the requirement.

## 7. Schedule

| Date | Step |
|---|---|
| Thu 10 Dec | Owner confirms venue and what counts as submitted with the guide; supplies the base paper reference |
| Fri 11 Dec | Collect 10 to 15 real related-work sources; I write the outline into a draft |
| Mon 14 Dec | Draft v1 complete (all sections, results from section 3 only) |
| Tue 15 to Wed 16 Dec | Guide's review; fix numbers against the registry, check every claim has its evidence class |
| Thu 17 Dec | Format to the venue template; plagiarism and similarity check; final read |
| **Fri 18 Dec** | **Submit** |
| Jan to Feb 2027 | Add real-PSTN results if collected; answer reviewer comments |

## 8. Writing rules

- Every number is copied from `docs/research/FINAL_METRICS_REGISTRY.md` with its evidence class and denominator.
- No result is invented, rounded favourably or pooled across different denominators.
- The owner and the guide are the authors; Claude drafts and checks, and the owner confirms the final text and takes responsibility for it. Check the venue's rules on AI-assisted writing and disclose use as the venue requires.
