# Tech Stack

| Layer | Technology | Why |
|---|---|---|
| Frontend | React + Vite | Components for upload, conversation, clarification options and the transparency panel; Vite dev server forwards /api to Flask |
| Voice input | Web Speech API: `SpeechRecognition` | Free speech-to-text built into Chrome and Edge |
| Voice output| Web Speech API: `speechSynthesis` | Free text-to-speech built into all modern browsers |
| Backend | Python + Flask | Simple web framework for the API routes |
| PDF reading | pypdf | Extracts text page by page |
| DOCX reading | python-docx | Reads paragraphs, headings and tables |
| TXT / CSV reading | Python built-ins (`csv` module) | No extra library needed |
| Embedding model | all-MiniLM-L6-v2 (sentence-transformers model, run by ChromaDB) | Small (80 MB), fast on a laptop CPU, good quality; 384 numbers per text |
| Vector database | ChromaDB | Stores vectors + text + metadata, similarity search, saves to disk, domain filter |
| Metadata database | SQLite (Python built-in `sqlite3`) | List of uploaded documents; no setup |
| Agents | Plain Python modules (`agents/`) | Conversation Memory, Query Understanding, Clarification, Retrieval, Response Generation + orchestrator; easy to read and explain |
| LLM | Groq API (`openai/gpt-oss-120b`), python-dotenv for the key | Writes grounded answers; rewrites follow-up questions; writes clarification questions; fallback for unclear query classification |
| Testing | pytest + Flask test client | 79 automated tests (LLM and, in M4 tests, the embedding model replaced by fakes) |
| Sample data | reportlab (PDF), python-docx (DOCX) | Creates the test documents |
| Analytics store | SQLite (`analytics.db`) | Question log, evidence references and voice events, kept apart from the knowledge base |
| Web server | gunicorn | Production server for the Flask app (one worker, several threads) |
| Container | Docker (multi-stage: Node build, Python runtime) | One image with the API and the built frontend |
| Hosting | Render (blueprint in `render.yaml`) | Persistent disk, HTTPS for voice input |
| CI | GitHub Actions | Runs the tests and the frontend build on every push |

