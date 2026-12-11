# Paper 1 submission-readiness checklist (2026-12-10)

Source: `paper/paper1/main.tex` (IEEEtran). Compiles to 6 pages with BibTeX, no warnings (OV-070). Status key: DONE, OWNER (the authors must supply), OPEN.

| # | Item | Status | Note |
|---|---|---|---|
| 1 | IEEE conference format, figure, table | DONE | Table I prints on its own page; adjust when text is final |
| 2 | Related work with verified citations | DONE (v1) | 16 entries, `REFERENCES_VERIFIED.md`; authors must read each source; check for published versions |
| 3 | Base paper cited and positioned | DONE | Verified on IEEE Xplore and in the Drive PDF; guide must confirm it is the approved base paper |
| 4 | Numbers match the registry and the Review 2 and Final Review slides | DONE for OV-006, OV-011B, OV-030 | OV-006 raw per-turn data and database are missing, so figures cannot be recomputed |
| 5 | LLM model name for OV-006 | DONE | Repo evidence: code default is llama-3.1-8b-instant; OV-006, OV-030 and OV-031 used openai/gpt-oss-20b via OMNI_GROQ_MODEL (scripts enforce it). The Review 2 slide listed the default. Authors should confirm the slide wording is corrected in any later deck |
| 6 | Design provenance of the turn controller (FlexDuo) | OWNER | A `\todo` remains in Related Work |
| 7 | Author names, affiliations, emails | OWNER | Placeholders. Only Kevin George (AJC23CS126) and guide Ms. Linsa Mathew are confirmed from documents |
| 8 | Acknowledgment and AI-assistance disclosure | OWNER | Follow the venue's policy |
| 9 | Venue chosen; template and page limit; "submitted" vs "accepted" rule | OWNER | Guide decision; verify Scopus indexing of the exact venue |
| 10 | Similarity report below 30% | OWNER | Needs an authorized Turnitin or iThenticate run. None exists; do not claim a figure |
| 11 | Guide review | OWNER | Not yet reviewed |
| 12 | Novelty and contribution | Stated modestly | Integration, gate and evidence discipline. Paper 2 (Experiment A) is the stronger contribution |
| 13 | Limitations | DONE | Includes the missed latency target and the lack of real-call data |
