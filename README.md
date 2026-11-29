# Development of AI-Based Knowledge Retrieval Platform with Query Resolution System

**Milestone 1:** knowledge base ingestion (PDF, DOCX, TXT, CSV → extraction → cleaning → chunking → embeddings → ChromaDB) and semantic retrieval.

**Milestone 2:** multi-agent query resolution and response generation:

```
User Query → Query Understanding Agent → Retrieval Agent → Response Generation Agent → Final Response
```

- **Query Understanding Agent:** classifies the query as factual, procedural, comparative or ambiguous, and routes it.
- **Retrieval Agent:** semantic search, ranking by relevance score, low-confidence filtering.
- **Response Generation Agent:** grounded answer from the retrieved chunks (Groq LLM), with source attribution and a confidence indicator.
- **Orchestrator:** runs the three agents in order, with error handling.

**Milestone 3:** conversation, clarification, voice and transparency:

```
User Query → Conversation Memory → Query Understanding → Clarification check → Retrieval → Response Generation
```

- **Clarification Agent:** detects ambiguous or multi-part questions, asks a targeted follow-up question with options, and refines the question after the user replies.
- **Conversation Memory Agent:** keeps each conversation's history and rewrites follow-ups ("what about casual leave?") into complete questions.
- **Voice input and text-to-speech:** ask by speaking (Web Speech API); answers are read aloud while the text is shown.
- **Response Transparency Panel:** shows the retrieved chunks, relevance scores and citation references next to every answer.

**Built with:** Python + Flask, ChromaDB, SQLite, Groq API (LLM), React + Vite (frontend).

![Architecture](docs/system_architecture.jpeg)

## How to run

You need Python 3.10+, Node.js 18+ and a free Groq API key from https://console.groq.com/keys.

**1. Backend** (terminal 1, in the project folder):

```bash
pip install -r requirements.txt
copy .env.example .env      # Windows (Mac/Linux: cp .env.example .env), then put your key in .env
python app.py               # API on http://localhost:5000
```

**2. Frontend** (terminal 2):

```bash
cd frontend
npm install
npm run dev                 # open http://localhost:5173
```

Upload the files in `sample_docs/hr_policy` with the domain `hr_policy`, and the files in `sample_docs/smart_home_support` with the domain `smart_home_support`. Then ask questions.

The first run downloads the embedding model (about 80 MB).

## Tests and evaluation

```bash
pytest                      # 35 tests (Milestones 1-3); no API key needed
python evaluate.py          # Milestone 1 retrieval evaluation -> evaluation/results.md
python evaluate_agents.py   # Milestone 2 evaluation -> evaluation/milestone2_results.md
```

## Files

```
app.py                      Flask API routes
config.py                   settings (chunk size, top-k, min score, Groq model)
ingestion.py                text extraction, cleaning, chunking
vector_store.py             embeddings + ChromaDB (store and search)
database.py                 SQLite list of uploaded documents
agents/
  memory_agent.py           M3 Conversation Memory Agent
  clarification_agent.py    M3 Clarification Agent
  query_understanding.py    M2.1 Query Understanding Agent
  retrieval_agent.py        M2.2 Retrieval Agent
  response_agent.py         M2.3 Response Generation Agent
  orchestrator.py           M2.4 multi-agent orchestration layer
  schemas.py                standard request/response format between agents
  prompts.py                LLM prompts
  llm.py                    Groq API wrapper
frontend/                   React app
  src/components/ChatPanel.jsx          conversation, voice input, read-aloud
  src/components/ClarificationCard.jsx  follow-up question with options
  src/components/TransparencyPanel.jsx  retrieved chunks, scores, citations
  src/hooks/useSpeech.js                Web Speech API (speech-to-text, text-to-speech)
evaluate.py                 Milestone 1 retrieval evaluation
evaluate_agents.py          Milestone 2 evaluation
sample_docs/                test documents: 2 domains x 4 file types
evaluation/                 test queries + results
tests/                      automated tests
docs/                       research, architecture, tech stack, evaluations
```

## API

| Method | Route | What it does |
|---|---|---|
| POST | `/api/upload` | Upload files (form fields `files`, `domain`) |
| GET | `/api/documents` | List uploaded documents |
| GET | `/api/domains` | List domains |
| POST | `/api/search` | `{"question", "top_k", "domain"}` → most relevant chunks with scores |
| POST | `/api/ask` | `{"question", "domain", "session_id", "clarification_reply"}` → answer, query type, sources, confidence, clarification, memory, transparency data |
| GET | `/api/session/<id>` | Conversation history of a session |
| DELETE | `/api/session/<id>` | Clear a conversation (New conversation button) |

## Results

| Milestone | Test | Result |
|---|---|---|
| 1 | Retrieval, 40 questions | Top-1 96.9 %, Top-3 100 %, Top-5 100 % |
| 2 | Query classification, 41 queries | 41 of 41 (100 %) |
| 2 | Retrieval Agent, 40 questions | factual 14/16, procedural 8/8, comparative 7/8, unavailable 7/8 |
| 2 | End-to-end answers (Groq `openai/gpt-oss-120b`), 14 questions | 12 of 14 passed |

Details are in [`docs/5_milestone2_agents.md`](docs/5_milestone2_agents.md) and [`docs/6_milestone3.md`](docs/6_milestone3.md).

Voice input needs Chrome or Edge and microphone permission (allowed on localhost).
