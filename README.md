# Voice RAG Assistant

An AI-based knowledge retrieval platform. It answers questions from your own documents, with citations, confidence and the evidence behind every answer. It asks for clarification when a question is unclear, remembers the conversation, supports voice input and spoken answers, and reports which questions the documents could not answer.

![Architecture](docs/system_architecture.jpeg)

## Features

- **Knowledge bases.** Upload PDF, DOCX, TXT and CSV files into separate domains. Text is extracted, cleaned, chunked by section, embedded and indexed.
- **Multi-agent query resolution.** Conversation Memory, Query Understanding, Clarification, Retrieval and Response Generation agents, coordinated by an orchestrator.
- **Grounded answers.** Answers use only retrieved passages and cite them. If the documents do not contain the answer, the system says so and suggests the closest topics.
- **Clarification.** Ambiguous, incomplete, context-free and multi-part questions get one targeted follow-up question with options.
- **Conversation memory.** Follow-ups such as "what about casual leave?" are rewritten into complete questions. Switching domain starts clean.
- **Chat history.** Conversations are saved in the browser, can be reopened or deleted from the History menu, and survive page reloads and server restarts.
- **Voice.** Speak a question, review the transcript, and hear the answer (Web Speech API).
- **Transparency.** An evidence panel shows retrieved passages, relevance scores, citations, rejected matches and agent timings.
- **Analytics and knowledge gaps.** A dashboard shows usage, answer confidence, common themes, unanswered questions, recurring gaps and voice reliability, with filtering and CSV export.
- **Production ready.** Admin token, rate limiting, health check, Docker image, Render blueprint and CI.

**Built with:** Python, Flask, ChromaDB, SQLite, Groq API, React, Vite.

## Quick start

Requirements: Python 3.10+, Node.js 18+, and a free [Groq API key](https://console.groq.com/keys).

```bash
pip install -r requirements-dev.txt
cp .env.example .env            # add GROQ_API_KEY
python app.py                   # API on http://localhost:5000
```

```bash
cd frontend
npm install
npm run dev                     # open http://localhost:5173
```

To load the sample documents automatically, start the API with `SEED_SAMPLE_DOCS=true`. Otherwise upload the files in `sample_docs/<domain>` with the matching domain name. The first run downloads the embedding model (about 80 MB).

Voice input needs Chrome or Edge and microphone permission.

## Sample knowledge bases

| Domain | Documents |
|---|---|
| `hr_policy` | employee handbook (PDF), leave policy (DOCX), remote work and IT FAQ (TXT), holiday calendar (CSV) |
| `smart_home_support` | thermostat manual (PDF), troubleshooting guide (DOCX), warranty and returns (TXT), product specifications (CSV) |
| `banking_support` | savings account guide (PDF), credit card terms (DOCX), loans FAQ (TXT), service charges (CSV) |

`python make_sample_docs.py` regenerates them.

## Deployment

The image serves the API and the built frontend from one service. On Render, create a Blueprint from this repository (`render.yaml`), set `GROQ_API_KEY`, and deploy. See [`docs/deployment.md`](docs/deployment.md) for sizing, the Vercel option and a production checklist.

```bash
docker build -t voice-rag-assistant .
docker run -p 10000:10000 -e GROQ_API_KEY=... -e SEED_SAMPLE_DOCS=true -v rag-data:/var/data voice-rag-assistant
```

## Configuration

Set through environment variables (see `.env.example`).

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | none | answer generation |
| `ADMIN_TOKEN` | empty | protects uploads, document removal and analytics |
| `RAG_DATA_DIR` | `./data` | storage location |
| `MIN_SCORE`, `TOP_K`, `LEXICAL_WEIGHT`, `RELATIVE_CUTOFF` | 0.45, 5, 0.10, 0.30 | retrieval |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | 800, 120 | chunking |
| `SEED_SAMPLE_DOCS` | false | load sample documents on first start |

The full list is in [`docs/8_technical_documentation.md`](docs/8_technical_documentation.md).

## Tests and evaluation

```bash
pytest                            # 79 tests, no API key needed
python evaluate.py                # M1 retrieval
python evaluate_agents.py         # M2 agents
python evaluate_conversation.py   # M3 clarification and memory
python evaluate_e2e.py            # M4 end-to-end, three domains, analytics validation
python evaluate_optimization.py   # M4 settings study
python demo_traffic.py <url>      # fill the analytics dashboard on a running instance
```

Reports are written to `evaluation/`. Answer-quality checks need `GROQ_API_KEY`.

## Project layout

```
app.py                      Flask API and frontend serving
config.py                   settings
ingestion.py                extraction, cleaning, chunking
vector_store.py             embeddings and ChromaDB
database.py                 document metadata (SQLite)
analytics.py                query analytics and knowledge gap detection
security.py                 admin token and rate limit
seed.py                     sample document loader
text_utils.py               shared text helpers
agents/                     memory, understanding, clarification, retrieval, response, orchestrator, prompts
frontend/src/               React app (chat, evidence, library, analytics, voice)
sample_docs/                three domains, four file types each
evaluation/                 labelled queries and reports
tests/                      automated tests
docs/                       documentation
Dockerfile, render.yaml     deployment
```

## API summary

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/ask` | ask a question |
| POST | `/api/upload` | upload documents (admin) |
| GET, DELETE | `/api/documents`, `/api/documents/<id>` | list and remove documents |
| POST | `/api/search` | raw semantic search |
| GET | `/api/analytics/overview` | analytics (admin) |
| GET | `/api/health` | health check |

All routes are listed in [`docs/8_technical_documentation.md`](docs/8_technical_documentation.md).

## Documentation

| Document | Contents |
|---|---|
| [`docs/7_milestone4.md`](docs/7_milestone4.md) | analytics, end-to-end testing, optimisation |
| [`docs/8_technical_documentation.md`](docs/8_technical_documentation.md) | architecture, pipelines, data models, API, configuration |
| [`docs/9_project_report.md`](docs/9_project_report.md) | project report |
| [`docs/deployment.md`](docs/deployment.md) | deployment guide |
| [`docs/demo_script.md`](docs/demo_script.md) | demonstration walkthrough |
| `docs/1` to `docs/6` | research, architecture, evaluations for milestones 1 to 3 |
