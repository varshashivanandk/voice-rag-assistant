# Milestone 4: Analytics, End-to-End Testing, Optimisation and Release

## Overview

```
Question ─▶ Memory ─▶ Understanding ─▶ Clarification ─▶ Retrieval ─▶ Response ─▶ Answer
                                                                                    │
                                                                       Analytics (separate SQLite store)
```

Every question that passes through the orchestrator is recorded in an analytics store. The store is a separate SQLite file (`analytics.db`) and references documents only by `doc_id`, `filename` and `chunk_id`. Recording runs after the answer is built and never raises, so analytics cannot affect an answer.

## 1. Query Analytics and Knowledge Gap Detection (M4.1)

Code: `analytics.py`, endpoints under `/api/analytics`, UI in `frontend/src/components/AnalyticsDashboard.jsx`.

### What is recorded
One row per resolved question (a multi-part question produces one row per part, linked by `turn_id`):

| Group | Fields |
|---|---|
| Question | original and resolved question, normalised key terms, theme, session |
| Classification | query type, classification confidence, routing path |
| Resolution | status (`answered`, `not_found`, `needs_clarification`, `error`), resolution path (`direct`, `follow_up`, `clarified`, `multi_part`, `clarification_requested`), clarification kind |
| Retrieval | best score, passages kept, passages filtered out, knowledge base searched |
| Response | confidence level and score, latency, input mode (typed or voice) |
| Evidence | per question: cited, retrieved and rejected passages with document, section, page and score |

Voice recognition outcomes (`success`, `low_confidence`, `no_speech`, `error`, `unsupported`) are stored separately in `voice_events`.

### Flags
A question is flagged when it is **unanswered** (nothing above the relevance threshold, or the passages did not contain the answer), **low confidence** (answered with weak evidence or poor citation coverage), or an **error**. Errors are not counted as knowledge gaps.

### Knowledge gap detection
1. Take all flagged questions in the selected filters.
2. Cluster them by similarity of their key terms (Jaccard similarity of stemmed content words, threshold `GAP_SIMILARITY`, default 0.5).
3. A cluster with at least `GAP_MIN_QUERIES` questions (default 2) is reported as a gap.

Each gap shows the question count, distinct sessions, first and last seen, the average best retrieval score, the closest existing document, a coverage kind and a priority:

| Kind | Meaning |
|---|---|
| Missing coverage | most questions found nothing relevant |
| Weak coverage | questions were answered, but only with low confidence |

| Priority | Questions in the cluster |
|---|---|
| High | 5 or more |
| Medium | 3 to 4 |
| Low | 2 |

**Re-check.** `POST /api/analytics/gaps/recheck` searches the knowledge base again for each gap. After a document is added, covered gaps are marked "Now covered".

### Dashboard
Summary cards (questions, resolution rate, unanswered, low confidence, clarification rate, average confidence, response time, voice share), a trend chart, confidence distribution, breakdowns by question type, knowledge base and resolution path, common themes, frequently asked questions, knowledge gaps, a searchable question log with evidence per question, and voice reliability. Every breakdown is clickable and acts as a filter.

### Filtering and grouping
All endpoints accept: `period` (`24h`, `7d`, `30d`), `date_from`, `date_to`, `domain`, `query_type`, `status`, `resolution`, `confidence`, `input_mode`, `theme`, `flag_reason`, `q` (text search) and `flagged`. `GET /api/analytics/group?by=` groups by domain, query type, status, resolution, confidence level, input mode, theme, clarification kind or flag reason.

### Validation
`evaluate_e2e.py` (section 6) compares the analytics store with the interactions it generated (interactions, questions, answered, unanswered, clarifications, errors, voice interactions), measures gap detection recall and false gaps against known unavailable questions, and then adds a document to confirm that the gap re-check marks the matching gap as covered and no other.

## 2. End-to-End Testing (M4.2)

Three knowledge domains, four file types each:

| Domain | Files |
|---|---|
| `hr_policy` | employee handbook (PDF), leave policy (DOCX), remote work and IT FAQ (TXT), holiday calendar (CSV) |
| `smart_home_support` | thermostat manual (PDF), troubleshooting guide (DOCX), warranty and returns (TXT), product specifications (CSV) |
| `banking_support` | savings account guide (PDF), credit card terms (DOCX), loans FAQ (TXT), service charges (CSV) |

`python evaluate_e2e.py` runs the labelled set through the full pipeline with all three domains loaded and no domain filter, and writes `evaluation/milestone4_e2e_results.md` and `evaluation/milestone4_metrics.json`.

| Area | Test set | Measured |
|---|---|---|
| Factual, procedural, comparative, unavailable questions | 60 questions (20 per domain) | retrieval accuracy, top-1, routing accuracy, unnecessary clarifications, false refusals, confidence, response time per agent |
| Response grounding | 18 questions (needs `GROQ_API_KEY`) | status, key fact present, expected document cited |
| Transparency data | every answered question | sources, chunks, scores and citation flags agree |
| Clarification | 13 queries | detection, resolution after reply, no clarification when not needed |
| Multi-turn memory and context switching | 4 conversations, 15 turns | memory consistency, context leakage across domains |
| Voice | 10 recognised-speech transcripts | retrieval from lower-case, unpunctuated text with filler words |
| Analytics | whole run | recording accuracy, gap recall, false gaps, re-check |

Automated tests (`pytest`, 79 tests) cover the units behind these checks. The analytics, API and optimisation tests (32) run offline: they use a deterministic stand-in for the embedding model, so they need no model download or API key.

Microphone capture and speech playback depend on the browser and are tested manually with `docs/voice_test_checklist.md`.

**Regression.** Milestones 1 to 3 evaluate the two original domains. Their evaluation scripts and tests load only those domains, so earlier results remain reproducible. After any change, run `pytest` and the evaluation scripts again and compare with the previous reports.

## 3. Optimisation (M4.3)

`python evaluate_optimization.py` compares settings on the same labelled questions and writes `evaluation/milestone4_optimization.md`.

### Retrieval
| Change | Purpose |
|---|---|
| Lexical re-ranking: a small bonus (`LEXICAL_WEIGHT`, default 0.10) for query words present in the chunk, used for ordering only | Exact terms such as model names and error codes outrank near-misses |
| Relative cutoff (`RELATIVE_CUTOFF`, default 0.30) | Drops passages far below the best match, so less irrelevant text reaches the model. Not applied to comparative questions, whose items have different best scores |
| All retrieval settings read from environment variables | Settings can be tuned without code changes |

The study sweeps chunk size (400 to 1200), overlap (60 to 200), similarity threshold (0.35 to 0.55), lexical weight and cutoff, and reports hit rate, top-1, mean reciprocal rank, refusal of unavailable questions, passages kept per question and search time. Defaults are the values in `config.py`; if the study favours other values, set them in the environment and re-index.

### Confidence and fallback
- Confidence level comes from the best cosine score (`HIGH_CONFIDENCE` 0.65, `MEDIUM_CONFIDENCE` 0.55).
- A level is lowered by one step when fewer than `MIN_GROUNDED_RATIO` (0.5) of the answer's sentences carry a citation.
- The study includes a calibration table (best score against whether the expected passage was found) to justify the thresholds.
- Unanswered questions return the closest related topics (`suggestions`) instead of a bare refusal.

### Prompts
- **Response generation:** numbers, dates, names and codes are copied exactly; the answer starts with the answer itself; facts from different products or documents are not combined; procedures keep the source order and add no steps; comparisons name a missing side.
- **Clarification:** one question of at most 20 words that does not repeat what the user said, with short options.
- **Memory rewrite:** product names, codes and numbers are preserved.
- The study compares the Milestone 3 and final answer prompts on the grounding set (needs `GROQ_API_KEY`).

### Routing
Added rules for "walk me through", "guide me", "troubleshoot", "what do I do", "pros and cons", "differ" and "similarities". The classification set grew from 41 to 51 labelled queries, including banking questions; all 51 are classified correctly by the rules alone.

### Memory
Sessions expire after `SESSION_TTL_MINUTES` (120) of inactivity and at most `MAX_SESSIONS` (500) are kept, so server memory stays bounded. History passed to the model is unchanged: at most 3 relevant turns and 1,200 characters.

### Voice
- Speech recognition: every outcome is reported (`success`, `low_confidence`, `no_speech`, `error`, `unsupported`) and shown on the dashboard; clear messages and a retry for each error; a secure-connection check; recovery when a recording ends without speech.
- Playback: answers are split into sentence-sized pieces so long answers are read completely; a voice matching the selected language is chosen automatically; pause, resume and stop work across pieces.
- Browser compatibility: unsupported browsers see a message and typing keeps working; Voice settings shows what the browser supports.

### Measurements

Measured with the Groq `openai/gpt-oss-120b` model on the three sample knowledge bases (103 chunks).

| Setting study | Hit rate | Top-1 | MRR | Unavailable refused |
|---|---|---|---|---|
| Milestone 3 baseline | 91.7 % | 79.2 % | 0.854 | 75 % |
| Final configuration | 91.7 % | 85.4 % | 0.885 | 75 % |

The final configuration adds a small lexical bonus to the ordering of results and a relative score cutoff. Scores and the absolute threshold are unchanged.

| Chunk size / overlap | Chunks | Hit rate | Top-1 | MRR |
|---|---|---|---|---|
| 400 / 60 | 124 | 93.8 % | 85.4 % | 0.896 |
| 400 / 120 | 125 | 95.8 % | 85.4 % | 0.906 |
| 400 / 200 | 128 | 97.9 % | 87.5 % | 0.924 |
| 600 / 120 | 107 | 91.7 % | 85.4 % | 0.885 |
| 800 / 120 (default) | 103 | 91.7 % | 85.4 % | 0.885 |
| 1200 / 120 | 103 | 91.7 % | 85.4 % | 0.885 |

Smaller chunks with more overlap retrieved the expected passage more often on this question set. Results for 600 characters and above were identical to the default because the sample sections are shorter than those sizes. Changing the default also changes the stored chunks, so the full test suite and the end-to-end evaluation should be repeated before adopting a new size. Search time stayed between 280 and 340 ms across all settings.

| Answer prompt | Checks passed | Average words |
|---|---|---|
| Milestone 3 | 83.3 % | 38.3 |
| Final | 88.9 % | 40.2 |

### End-to-end results

| Measure | Result |
|---|---|
| Relevant chunk retrieved (60 questions) | 55 (91.7 %) |
| Top-1 on answerable questions | 41 of 48 (85.4 %) |
| Routing to the correct domain | 48 of 48 |
| Unnecessary clarification requests | 0 of 48 |
| False refusals | 4 of 48 |
| Grounded answers | 17 of 18 (94.4 %) |
| Clarification detection / resolution | 13 of 13 / 7 of 7 |
| Memory consistency | 14 of 15 (93.3 %), 0 context leaks |
| Voice transcripts | 8 of 10 |
| Analytics accuracy | all counts match (135 of 135) |
| Knowledge gaps detected | 12 of 12 |
| Response time | average 2.8 s, p95 6.5 s |

Response time includes Groq free-tier rate-limit retries. Generation takes about 1.7 s on average and retrieval about 1.1 s in this run.

## 4. Documentation and demonstration (M4.4)

| Document | Contents |
|---|---|
| `README.md` | overview, setup, tests, API summary |
| `docs/8_technical_documentation.md` | architecture, components, pipelines, data models, API, configuration, execution |
| `docs/9_project_report.md` | problem, objectives, design, implementation, testing, optimisation, limitations, results, future work |
| `docs/deployment.md` | deploying to Render (single service) or Render plus Vercel |
| `docs/demo_script.md` | final demonstration walkthrough |
