# Technical Documentation

## 1. Architecture

```mermaid
flowchart LR
    UI[React UI<br/>chat, voice, evidence, analytics] -->|/api| API[Flask API<br/>app.py]
    API --> ING[Ingestion<br/>ingestion.py]
    API --> ORC[Orchestrator<br/>agents/orchestrator.py]
    ING --> VS[(ChromaDB<br/>vectors + metadata)]
    ING --> META[(SQLite<br/>metadata.db)]
    ORC --> MEM[Conversation Memory Agent]
    ORC --> QU[Query Understanding Agent]
    ORC --> CL[Clarification Agent]
    ORC --> RET[Retrieval Agent]
    ORC --> RES[Response Generation Agent]
    RET --> VS
    RES --> LLM[Groq LLM]
    ORC --> AN[Analytics<br/>analytics.py]
    AN --> ADB[(SQLite<br/>analytics.db)]
```

The system diagram is in `docs/system_architecture.jpeg`.

| Layer | Implementation |
|---|---|
| User interface | React 18 + Vite. Assistant view (conversation, voice, evidence panel), library panel, analytics dashboard |
| API | Flask (`app.py`), served by gunicorn in production. Also serves the built frontend |
| Ingestion | `ingestion.py`: extraction, cleaning, section and sentence-aware chunking |
| Vector store | ChromaDB (cosine similarity), embeddings from all-MiniLM-L6-v2 (384 dimensions) |
| Agents | Plain Python modules in `agents/`, coordinated by `agents/orchestrator.py` |
| LLM | Groq API (default `openai/gpt-oss-120b`) for answers, follow-up rewriting, clarification wording and classification fallback |
| Storage | `data/uploads` (original files), `metadata.db`, `chroma/`, `analytics.db` |
| Voice | Browser Web Speech API: `SpeechRecognition` and `speechSynthesis` |

## 2. Components and agents

| Component | File | Responsibility |
|---|---|---|
| Conversation Memory Agent | `agents/memory_agent.py` | Stores each session's turns, detects follow-ups, selects at most 3 relevant turns (1,200 characters), rewrites follow-ups into standalone questions, supplies a domain hint, holds pending clarifications. Sessions expire after inactivity |
| Query Understanding Agent | `agents/query_understanding.py` | Classifies a question as factual, procedural, comparative or ambiguous (rules first, LLM fallback below 0.6 confidence), normalises it and chooses the route (`single_search`, `multi_search`, `clarification`) |
| Clarification Agent | `agents/clarification_agent.py` | Detects ambiguous, incomplete, missing-context, multiple-interpretation and multi-part questions; asks one targeted question with options; refines the question after the reply |
| Retrieval Agent | `agents/retrieval_agent.py` | Semantic search (one search per item for comparisons), de-duplication, ranking with lexical bonus, threshold and relative cutoff, rejected-match reporting |
| Response Generation Agent | `agents/response_agent.py` | Builds the prompt from retrieved passages, generates a cited answer, maps citations to sources, computes the confidence indicator |
| Orchestrator | `agents/orchestrator.py` | Runs the agents in order, times each step (trace), handles errors, builds suggestions, records analytics |
| Analytics | `analytics.py` | Stores and aggregates question activity, detects knowledge gaps, records voice events |
| Security | `security.py` | Admin token check, per-client rate limit |
| Seeding | `seed.py` | Loads the sample documents into an empty knowledge base |

### Query resolution flow

```mermaid
flowchart TD
    Q[Question] --> M[Conversation Memory<br/>rewrite follow-up]
    M --> U[Query Understanding<br/>type and route]
    U --> C{Clarification needed?}
    C -- yes --> A[Ask follow-up question<br/>keep original, wait for reply]
    A --> R2[Reply refines the question] --> U
    C -- no --> RT[Retrieval<br/>search, rank, filter]
    RT --> I{Several knowledge bases<br/>equally likely?}
    I -- yes --> A
    I -- no --> G[Response Generation<br/>cited answer, confidence]
    G --> F[Final response<br/>answer, sources, evidence, suggestions]
    F --> AN[Record analytics]
```

Steps for a normal question:
1. **Memory.** A follow-up ("what about casual leave?") is rewritten using only the relevant earlier turns.
2. **Understanding.** The question is classified and routed.
3. **Clarification check.** Ambiguous, incomplete, context-free and multi-part questions are handled before retrieval. Multi-part questions about one document are answered together.
4. **Retrieval.** Top-k passages above `MIN_SCORE`, ranked, then trimmed by the relative cutoff. Nothing above the threshold means "not found".
5. **Multiple interpretations.** If no knowledge base is selected and the best passages from two knowledge bases score within 0.08, the user is asked which one is meant.
6. **Response.** The model answers only from numbered passages and cites them. A reply of `INSUFFICIENT_CONTEXT` becomes "not found".
7. **Output.** Answer, sources, confidence, evidence (chunks, scores, rejected matches), agent timings, suggestions and the analytics record id.

## 3. Knowledge ingestion pipeline

| Step | Detail |
|---|---|
| Upload | `POST /api/upload`; extension must be PDF, DOCX, TXT or CSV; size limit `MAX_UPLOAD_MB`; the file is stored as `<doc_id>_<safe name>` |
| Parsing | PDF: text per page with page numbers. DOCX: paragraphs (headings kept as capitals) and tables as `Header: value` rows. TXT: UTF-8 with Latin-1 fallback. CSV: each row becomes a sentence prefixed with the table name |
| Cleaning | Normalises quotes, joins hyphenated line breaks, removes page footers and blank lines |
| Chunking | Splits at headings, groups whole sentences up to `CHUNK_SIZE` characters, repeats up to `CHUNK_OVERLAP` characters at the next chunk |
| Embedding | all-MiniLM-L6-v2, one 384-value vector per chunk |
| Indexing | ChromaDB with metadata: `doc_id`, `filename`, `domain`, `chunk_index`, `section`, `page`. Document record in SQLite |

A document can be removed with `DELETE /api/documents/<id>`: its chunks, record and stored file are deleted.

## 4. Data models

### SQLite `metadata.db`
`documents(id, filename, file_type, domain, num_chunks, uploaded_at)`

### SQLite `analytics.db`
`queries`

| Column | Meaning |
|---|---|
| `id`, `turn_id`, `session_id`, `created_at` | identifiers and UTC time |
| `query`, `resolved_query`, `terms`, `theme` | question text, standalone form, stemmed key terms, theme (section heading or key terms) |
| `query_type`, `classification_confidence`, `routing_path` | classification |
| `selected_domain`, `domain` | knowledge base chosen by the user, and the one that supplied the evidence |
| `status`, `resolution`, `clarification_kind`, `is_follow_up` | outcome and path |
| `confidence_level`, `confidence_score`, `top_score`, `chunks_kept`, `filtered_out` | evidence quality |
| `input_mode`, `latency_ms` | typed or voice, total time |
| `flag_reason`, `error` | `unanswered`, `low_confidence` or `error`; error text |

`query_sources(query_id, role, doc_id, filename, domain, section, page, chunk_id, score)` where `role` is `cited`, `retrieved` or `rejected`.
`voice_events(id, created_at, event, error_code, lang, confidence)`.

### ChromaDB collection `knowledge_base`
Document: chunk text. ID: `<doc_id>_<n>`. Metadata: `doc_id`, `filename`, `domain`, `chunk_index`, `section`, `page` (0 = none).

### Session memory
In-process dictionary: `session_id → {turns, pending clarification, last used}`. Not persisted by the server and cleared on restart; see Chat history below for how saved conversations rebuild it.

### Chat history
Saved conversations live in the browser (`localStorage`, key `rag-conversations`): up to 30 conversations of up to 30 turns, with trace data removed and passage text shortened. The server stores nothing, so history works on hosts with temporary disks. When a saved conversation is opened, the frontend sends its last turns to `POST /api/session/<id>/restore`, which rebuilds the server-side memory so follow-up questions keep working after a restart. A clarification that was waiting for a reply cannot be restored; the question is shown with a note to ask it again. History is per browser and is not shared between devices.

### Final response (`POST /api/ask`)
`query`, `status`, `answer`, `query_type`, `sources[]`, `confidence{level,score,reason}`, `understanding`, `retrieval{chunks[],rejected[],top_score,min_score,filtered_out}`, `memory`, `clarification`, `parts[]`, `trace[]`, `suggestions[]`, `latency_ms`, `analytics{turn_id,ids[]}`, `errors[]`.

## 5. API

Routes marked **admin** require the header `X-Admin-Token: <token>` (or `Authorization: Bearer <token>`) when `ADMIN_TOKEN` is set.

| Method | Route | Description |
|---|---|---|
| GET | `/api/health` | status, version, document and chunk counts, LLM configured, admin protection, seeding |
| GET | `/api/admin/check` | whether a token is required and whether the request is authorised |
| POST | `/api/upload` | **admin.** Form fields `files`, `domain` |
| GET | `/api/documents` | list documents |
| DELETE | `/api/documents/<id>` | **admin.** Remove a document |
| GET | `/api/domains` | list knowledge bases |
| POST | `/api/search` | `{question, top_k, domain}` returns ranked chunks with scores |
| POST | `/api/ask` | `{question, domain, session_id, clarification_reply, input_mode}`; rate limited |
| GET, DELETE | `/api/session/<id>` | conversation history, clear conversation |
| POST | `/api/session/<id>/restore` | `{turns[]}` rebuilds an empty session from client-held history; no effect if the session exists; rate limited |
| POST | `/api/analytics/voice-event` | `{event, error_code, lang, confidence}`; rate limited |
| GET | `/api/analytics/overview` | **admin.** Summary, trend, breakdowns, themes, frequent questions, gaps, voice |
| GET | `/api/analytics/group?by=` | **admin.** Grouped counts |
| GET | `/api/analytics/queries` | **admin.** Paginated question log (`limit`, `offset`) with evidence |
| GET | `/api/analytics/queries/<id>` | **admin.** One question with evidence |
| GET | `/api/analytics/gaps` | **admin.** Knowledge gaps |
| POST | `/api/analytics/gaps/recheck` | **admin.** Re-check gaps against current documents |
| GET | `/api/analytics/export` | **admin.** CSV export |
| DELETE | `/api/analytics` | **admin.** Delete all analytics data |

Analytics routes accept the filters listed in `docs/7_milestone4.md`. Errors are JSON: `{"error": "..."}`.

## 6. Configuration

All values are environment variables (a `.env` file is read in development).

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | none | LLM access. Without it, answers fall back to listing sources |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | model |
| `ADMIN_TOKEN` | empty | protects uploads, document removal and analytics; empty means open |
| `RAG_DATA_DIR` | `./data` | uploads, ChromaDB, SQLite files |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | 800, 120 | chunking (re-upload documents after a change) |
| `TOP_K`, `MIN_SCORE` | 5, 0.45 | retrieval |
| `LEXICAL_WEIGHT`, `RELATIVE_CUTOFF` | 0.10, 0.30 | ranking and filtering |
| `HIGH_CONFIDENCE`, `MEDIUM_CONFIDENCE`, `MIN_GROUNDED_RATIO` | 0.65, 0.55, 0.5 | confidence levels |
| `SESSION_TTL_MINUTES`, `MAX_SESSIONS` | 120, 500 | conversation memory limits |
| `GAP_MIN_QUERIES`, `GAP_SIMILARITY` | 2, 0.5 | knowledge gap detection |
| `MAX_UPLOAD_MB` | 25 | upload size limit |
| `RATE_LIMIT_PER_MIN` | 30 | requests per minute per client for `/api/ask`; 0 disables |
| `TRUST_PROXY` | false | read client address and scheme from proxy headers (set behind Render) |
| `CORS_ORIGINS` | empty | comma-separated origins allowed when the frontend is hosted separately |
| `SEED_SAMPLE_DOCS` | false | load the sample documents when the knowledge base is empty |
| `VITE_API_URL` (frontend build) | empty | API base URL when hosted separately |

## 7. Environment requirements

- Python 3.10 or newer (3.12 used in the container), Node.js 18 or newer for the frontend build.
- About 1 GB of memory for the API (ChromaDB and the embedding runtime). The embedding model (about 80 MB) is downloaded on first use, or at image build time in Docker.
- Persistent disk for `RAG_DATA_DIR` if uploads and analytics must survive restarts.
- Voice input needs Chrome or Edge, microphone permission and a secure origin (`https` or `localhost`).

## 8. Running

**Local development**
```bash
pip install -r requirements-dev.txt
cp .env.example .env            # add GROQ_API_KEY
python app.py                   # API on :5000

cd frontend && npm install && npm run dev      # UI on :5173, proxies /api to :5000
```

**Single-process run (built frontend served by Flask)**
```bash
cd frontend && npm ci && npm run build && cd ..
SEED_SAMPLE_DOCS=true gunicorn app:app --bind 0.0.0.0:5000 --workers 1 --threads 4
```

Use one worker: conversation memory is held in process memory. Use threads for concurrency.

**Docker**
```bash
docker build -t voice-rag-assistant .
docker run -p 10000:10000 -e GROQ_API_KEY=... -e SEED_SAMPLE_DOCS=true -v rag-data:/var/data voice-rag-assistant
```

**Tests and evaluation**
```bash
pytest
python evaluate_e2e.py
python evaluate_optimization.py
```

Deployment on Render and Vercel is described in `docs/deployment.md`.
