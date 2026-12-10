# Verified reference database for Paper 1 (OV-069)

Verification date: 2026-12-10. Method: bibliographic metadata (title, full author list, identifier, year) retrieved through a paper-index lookup for each arXiv ID, and for the base paper from its IEEE Xplore page and the PDF in the owner's Drive folder. **Not yet done:** an independent check of each entry on the publisher or arXiv website, and a check for published (journal or conference) versions. Cite published versions where they exist and the authors have verified them. Abstract-level reading only for the arXiv entries; the authors must read each work before relying on it. Source file: `paper/paper1/references.bib`.

| Key | Citation (IEEE order as in the paper) | Used for | Verification |
|---|---|---|---|
| padmaja2026 | D. L. Padmaja, D. Kalwa, L. Gurrala, J. Kumar, "Development of AI-Powered Voice Agent System for Business Communication: A Latency Optimization Approach," 2026 IEEE I3CTCON, Lonavala, India, 14-15 Mar 2026, DOI 10.1109/I3CTCON68242.2026.11507584 | Base paper; closest prior system | IEEE Xplore page (title, 4 authors, DOI, dates, added 11 May 2026) and Drive PDF (read; its results are preliminary local testing) |
| defossez2024moshi | A. Defossez et al., "Moshi: a speech-text foundation model for real-time dialogue," arXiv:2410.00037, 2024 | End-to-end full duplex (160 ms theoretical, 200 ms practice) | Index metadata and abstract |
| fang2024llamaomni | Q. Fang et al., "LLaMA-Omni," arXiv:2409.06666, 2024 | End-to-end low latency (226 ms) | Index metadata and abstract |
| qiu2026tutorial | J. Qiu et al., "Building enterprise realtime voice agents from scratch: A technical tutorial," arXiv:2603.05413, 2026 | Cascaded pipeline still practical; 755 ms time-to-first-audio with function calling | Index metadata and abstract |
| nguyen2022dgslm | T. A. Nguyen et al., "Generative spoken dialogue language modeling," arXiv:2203.16502, 2022 | Turn taking from two-channel audio | Index metadata and abstract |
| ekstedt2022vap | E. Ekstedt, G. Skantze, "Voice activity projection," arXiv:2205.09812, 2022 | Turn-shift and backchannel prediction | Index metadata and abstract |
| liao2025flexduo | B. Liao et al., "FlexDuo," arXiv:2502.13472, 2025 | Idle-state duplex controller; naming of our turn controller | Index metadata and abstract |
| zou2026lts | W. Zou et al., "LTS-VoiceAgent," arXiv:2601.19952, 2026 | Cascaded streaming latency | Index metadata and abstract |
| jung2026speculative | K. Jung et al., "Hiding tool latency ... speculative execution," arXiv:2610.07641, 2026 | Speculative tool execution | Index metadata and abstract |
| yao2022react | S. Yao et al., "ReAct," arXiv:2210.03629, 2022 | Tool-using agents | Index metadata and abstract |
| ruan2023toolemu | Y. Ruan et al., "Identifying the risks of LM agents with an LM-emulated sandbox," arXiv:2309.15817, 2023 | Tool risk evaluation | Index metadata and abstract |
| yao2024taubench | S. Yao et al., "tau-bench," arXiv:2406.12045, 2024 | Database-state evaluation, reliability over trials | Index metadata and abstract |
| lewis2020rag | P. Lewis et al., "Retrieval-augmented generation for knowledge-intensive NLP tasks," arXiv:2005.11401, 2020 | RAG | Index metadata and abstract |
| radford2022whisper | A. Radford et al., "Robust speech recognition via large-scale weak supervision," arXiv:2212.04356, 2022 | ASR robustness | Index metadata and abstract |
| basu2026indic | A. Basu et al., "Factors affecting ASR performance ... Indic languages," arXiv:2606.09335, 2026 | Telephone codecs and noise as ASR factors | Index metadata and abstract |
| walker1997paradise | M. A. Walker et al., "PARADISE," arXiv:cmp-lg/9704004, 1997 | Spoken-dialogue evaluation framework | Index metadata and abstract |

Claims in the paper that rest on these abstracts are limited to what the abstracts state (latency figures, design ideas). Do not add claims beyond them without reading the full texts.
