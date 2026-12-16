# Development of an AI-Based Knowledge Retrieval Platform with Query Resolution System

Project Report

## 1. Problem statement

Organisations keep policies, manuals, price lists and procedures in documents of different formats. Finding an answer means searching several files by hand, and keyword search fails when the question is worded differently from the document. Chat assistants built on language models answer fluently but can state facts that are not in the organisation's documents, and they give no way to check a claim. A support or HR team also has no view of which questions its documents fail to answer.

## 2. Objectives

1. Ingest documents (PDF, DOCX, TXT, CSV) into searchable knowledge bases, one per domain.
2. Answer questions only from retrieved evidence, with citations and a confidence indicator.
3. Handle real conversation: follow-up questions, ambiguous or incomplete questions, and several questions in one.
4. Support voice input and spoken answers in the browser.
5. Show the evidence behind every answer.
6. Measure how the system is used and where the knowledge base is missing or weak.
7. Deliver the system as a deployable application with tests, evaluation and documentation.

## 3. System design

The platform is a retrieval-augmented generation system with a small set of cooperating agents. The architecture, data flow and data models are described in `docs/8_technical_documentation.md`.

| Stage | Component |
|---|---|
| Knowledge ingestion | Extraction, cleaning, section-aware chunking, embeddings (all-MiniLM-L6-v2), ChromaDB index, SQLite metadata |
| Conversation memory | Per-session history, follow-up detection, rewriting into standalone questions, bounded context, saved conversations restored from the browser |
| Query understanding | Rule-based classification with LLM fallback; routing to single search, multi-search or clarification |
| Clarification | Detection of ambiguous, incomplete, missing-context, multiple-interpretation and multi-part questions; targeted follow-up questions with options |
| Retrieval | Semantic search, lexical re-ranking, similarity threshold, relative cutoff, rejected-match reporting |
| Response generation | Answer from numbered passages only, citations, "not found" when evidence is insufficient, calibrated confidence |
| Transparency | Evidence panel with chunks, scores, citations, rejected matches and agent timings |
| Voice | Web Speech API for input and output, with reliability reporting |
| Analytics | Per-question records, confidence and theme analysis, knowledge gap detection, dashboard |
| Delivery | Flask API serving the React app, Docker image, Render blueprint, continuous integration |

Design decisions:
- **Plain Python agents** rather than an agent framework, so each responsibility is a readable module with a defined input and output (`agents/schemas.py`).
- **Rules first, LLM second.** Classification, clarification detection and fallbacks use rules; the LLM is used where language understanding is needed (answers, rewriting, wording). The system still works, with reduced answer quality, if the LLM is unavailable.
- **Evidence before answer.** The model sees only retrieved passages and must cite them; unsupported answers become "not found".
- **Analytics kept separate** from the knowledge base, with references by identifier only.

## 4. Implementation

Backend: Python, Flask, ChromaDB, SQLite, Groq API. Frontend: React and Vite, Web Speech API. Details of each milestone:

| Milestone | Scope | Document |
|---|---|---|
| 1 | Ingestion and semantic retrieval | `docs/1_research_notes.md`, `docs/2_system_architecture.md`, `docs/4_retrieval_evaluation.md` |
| 2 | Query understanding, retrieval and response agents, orchestration | `docs/5_milestone2_agents.md` |
| 3 | Clarification, conversation memory, voice, transparency | `docs/6_milestone3.md` |
| 4 | Analytics, multi-domain testing, optimisation, release | `docs/7_milestone4.md` |

## 5. Testing

- **Unit and integration tests** (`pytest`, 79 tests): ingestion, search, agents, API, analytics, security, optimisation logic. The language model is replaced by a fake; analytics, API and optimisation tests also replace the embedding model so they run offline.
- **Evaluation scripts:** `evaluate.py` (M1 retrieval), `evaluate_agents.py` (M2), `evaluate_conversation.py` (M3), `evaluate_e2e.py` (M4 end to end, three domains), `evaluate_optimization.py` (M4 settings study).
- **Manual voice tests:** `docs/voice_test_checklist.md`.

The Milestone 4 end-to-end test covers factual, procedural and comparative questions, unavailable questions, ambiguous and incomplete questions, multi-turn conversations, context switching across three domains, recognised-speech transcripts, transparency consistency and analytics accuracy. Test design and metrics are in `docs/7_milestone4.md`; results are written to `evaluation/milestone4_e2e_results.md`.

## 6. Optimisation

Retrieval ranking and filtering, confidence calibration, prompts, routing rules, memory limits and voice handling were reviewed and tuned in Milestone 4. The settings study (`evaluate_optimization.py`) reports each setting's effect on hit rate, top-1 accuracy, mean reciprocal rank, refusal of unavailable questions, context size and search time, and compares the Milestone 3 baseline with the final configuration. See `docs/7_milestone4.md` and `evaluation/milestone4_optimization.md`.

## 7. Results

| Milestone | Test | Result |
|---|---|---|
| 1 | Retrieval, 40 questions | Top-1 96.9 %, Top-3 100 %, Top-5 100 % |
| 2 | Query classification, 41 queries | 41 of 41 (100 %) |
| 2 | Retrieval Agent, 40 questions | factual 14/16, procedural 8/8, comparative 7/8, unavailable 7/8 |
| 2 | End-to-end answers, 14 questions | 12 of 14 passed |
| 3 | Clarification detection, 24 queries | 24 of 24 (100 %) |
| 3 | Clarification resolution, 13 replies | 13 of 13 (100 %) |
| 3 | Multi-turn conversations, 13 turns | 12 of 13 (92.3 %) |
| 4 | Query classification, 51 queries | 51 of 51 (rules only) |
| 4 | Retrieval, 60 questions, three domains | relevant chunk retrieved for 55 of 60 (91.7 %); top-1 41 of 48 answerable (85.4 %) |
| 4 | Query routing to the right domain | 48 of 48 (100 %) |
| 4 | Unnecessary clarifications on answerable questions | 0 of 48 |
| 4 | Grounded answers (expected status, key fact, expected document) | 17 of 18 (94.4 %) |
| 4 | Clarification detection and resolution, 13 queries | 13 of 13 and 7 of 7 (100 %) |
| 4 | Multi-turn memory, 15 turns | 14 of 15 (93.3 %); 0 of 7 new questions received earlier context |
| 4 | Voice transcripts, 10 inputs | 8 of 10 (80 %) |
| 4 | Transparency data consistent | 44 of 44 (100 %) |
| 4 | Analytics compared with actual interactions | 135 of 135 recorded; all counts match |
| 4 | Knowledge gap detection | 12 of 12 known gaps found; 9 additional weak-coverage groups reported among 21 |
| 4 | Gap re-check after adding a document | covered gap detected; 0 other gaps wrongly marked covered |
| 4 | Response time (Groq, free tier) | average 2.8 s, median 2.2 s, 95th percentile 6.5 s |
| 4 | Optimisation, M3 baseline to final | top-1 79.2 % to 85.4 %; mean reciprocal rank 0.854 to 0.885; hit rate 91.7 % unchanged |
| 4 | Answer prompt, M3 to final | 83.3 % to 88.9 % of checks passed |

Full reports: `evaluation/milestone4_e2e_results.md` and `evaluation/milestone4_optimization.md`.

## 8. Limitations

- Retrieval quality depends on a small general-purpose embedding model and on the structure of the source documents. Scanned PDFs without a text layer are not supported (no OCR).
- Answers need an LLM API key. Without it the system returns the best matching passages.
- Server-side conversation memory is held in process memory and requires a single server process. Saved conversations live in the browser and rebuild the server session when reopened, so history is per browser and not shared between devices.
- Clarification and classification rules are tuned for English and for the sample domains; other domains may need additional rules or examples.
- Voice features rely on the browser's Web Speech API: Chrome or Edge, an internet connection for recognition, and a secure origin. Recognition accuracy varies with accent and noise.
- Knowledge gap detection groups questions by shared key terms; paraphrases using different vocabulary can fall into separate groups.
- Access control is a single shared admin token, not per-user accounts.
- A fixed relevance threshold cannot fully separate weakly matching answerable questions from questions the documents do not cover. In the end-to-end test, 4 of 48 answerable questions scored between 0.35 and 0.46 and were refused, and one unavailable question scored 0.49 and was answered.
- 17 of 44 answered questions received Low confidence because confidence is derived from the embedding similarity of the best passage, which is conservative for this model.
- The sample knowledge bases are small. Results on large document collections have not been measured.

## 9. Future enhancements

- Hybrid retrieval with a keyword index and a cross-encoder re-ranker; OCR for scanned documents.
- Server-side conversation history with user accounts, stored in a database, so history follows the user across devices and several server processes can share memory.
- Embedding-based clustering of unanswered questions for gap detection; automatic suggested document outlines for each gap.
- User accounts and roles, per-domain access, and document versioning.
- Answer feedback (helpful or not helpful) feeding the analytics.
- Multilingual questions and answers; server-side speech recognition for browsers without the Web Speech API.
- Streaming answers and scheduled re-indexing from external sources.
