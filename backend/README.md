# RAG Knowledge Base Platform — Backend

A **FastAPI** backend for an agentic RAG (Retrieval-Augmented Generation) platform. It does two things:

1. **Builds knowledge bases automatically** — give it a subject, and a **LangGraph** multi-agent pipeline researches the web, extracts content from pages and PDFs, cleans and chunks it, embeds it, and uploads vectors to **Pinecone** — pausing for human approval at key decision points.
2. **Answers questions over that knowledge** — a multi-agent chat engine (query rewriting → retrieval → controller → style selection → generation) with streaming responses, grounded in the indexed content.

The frontend is a separate **React + TypeScript (Vite)** app (see `../frontend/vite-project`).

## Tech Stack

| Layer | Technology |
|-------|-----------|
| API | FastAPI, Uvicorn, Pydantic v2 |
| Orchestration | LangGraph, LangChain |
| LLMs | Groq (Llama 3.1), with optional OpenAI, Google Gemini, Anthropic, Ollama |
| Vector DB | Pinecone |
| Embeddings | sentence-transformers (`all-MiniLM-L6-v2`, 384-dim) |
| Web search / extract | Tavily |
| PDF / OCR | PyMuPDF, pdfplumber, SarvamAI |
| Database | MySQL (via aiomysql) |
| Auth | JWT (HS256) |

## Project Structure

```
backend/
├── app/
│   ├── main.py                 # FastAPI app + lifespan (DB pool, config validation)
│   ├── config.py               # Environment configuration & validation
│   ├── api/
│   │   └── routes.py           # Pipeline endpoints (start/status/resume/SSE/logs)
│   ├── auth/                   # JWT signup / signin / me
│   ├── data/                   # Projects, conversations & messages (CRUD)
│   ├── chat/
│   │   ├── workflow.py         # Two LangGraph chat graphs (global + KB)
│   │   ├── query_analyzer.py   # Query intent analysis
│   │   ├── smart_retriever.py  # Metadata-aware Pinecone retrieval
│   │   ├── prompt_builder.py   # Token-budgeted prompt assembly
│   │   ├── routes.py           # /chat completions (sync + streaming), upload, models
│   │   └── prompts/            # YAML agent prompts (controller, generator, etc.)
│   ├── pipeline/
│   │   ├── graph.py            # LangGraph pipeline builder
│   │   ├── runner.py           # RAGPipelineRunner, SessionManager
│   │   ├── services.py         # Groq, Tavily, Pinecone, Embedding services
│   │   ├── storage.py          # Per-session file storage
│   │   ├── state.py            # PipelineState / log schemas
│   │   └── nodes/              # Pipeline node implementations (sprint1–5, chunking, OCR, tables)
│   ├── db/                     # MySQL pool + schema init
│   └── models/                 # Pydantic request/response schemas
├── requirements.txt
└── README.md
```

## Setup

1. **Create a virtual environment & install dependencies:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Configure environment** — create a `.env` file in `backend/`:
   ```bash
   # Required
   TAVILY_API_KEY=...
   PINECONE_API_KEY=...
   GROQ_API_KEY=...

   # MySQL
   MYSQL_HOST=localhost
   MYSQL_PORT=3306
   MYSQL_USER=root
   MYSQL_PASSWORD=your_password
   MYSQL_DATABASE=rag_project

   # JWT
   JWT_SECRET_KEY=your_secret_key

   # Optional — additional chat LLM providers
   OPENAI_API_KEY=
   GOOGLE_API_KEY=
   ANTHROPIC_API_KEY=
   SARVAM_API_KEY=

   # Optional — frontend origin for CORS
   FRONTEND_URL=http://localhost:5173
   ```
   See `config.py` for the full list of tunable settings (chunking, OCR, Pinecone region, embedding model, etc.).

3. **Ensure MySQL is running.** Tables are created automatically on startup.

## Running the Application

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

On a successful start you should see `✅ All environment variables loaded successfully!`

- **API:** http://localhost:8000
- **Interactive docs:** http://localhost:8000/docs
- **Health check:** http://localhost:8000/health  (`config_valid: true` when keys are set)

> For full day-to-day run instructions (MySQL, backend, and frontend together), see `../RUN.md`.

## API Overview

### Pipeline — `/pipeline`
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/pipeline/start` | Start a new pipeline for a subject |
| GET | `/pipeline/{id}/status` | Poll status / interrupt / completion report |
| POST | `/pipeline/{id}/resume` | Resume a paused pipeline with a user selection |
| GET | `/pipeline/{id}/events` | **SSE** stream of real-time pipeline events |
| GET | `/pipeline/{id}/logs` | Agent execution logs |
| DELETE | `/pipeline/{id}` | Delete a session and clean up |

### Auth — `/auth`
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/signup` | Register a user, returns JWT |
| POST | `/auth/signin` | Log in, returns JWT |
| GET | `/auth/me` | Current authenticated user |

### Data — `/data`
CRUD for **projects**, **conversations**, **messages**, and **global conversations** (e.g. `/data/projects`, `/data/projects/{id}/conversations`, `/data/conversations/{id}/messages`). See `/docs` for the full list.

### Chat — `/chat`
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/chat/completions` | Generate an answer (grounded in a project's KB or global) |
| POST | `/chat/completions/stream` | Streaming answer (SSE) |
| POST | `/chat/upload` | Upload a file (e.g. PDF) to attach to a chat |
| GET | `/chat/models` | List available chat models |

## Knowledge-Building Pipeline (LangGraph)

The pipeline runs as a stateful graph. **Bold** steps pause for human-in-the-loop selection.

1. **Generate sub-subjects** — LLM expands the subject into sub-topics
2. **➤ Sub-subject selection** *(human-in-the-loop)*
3. **Discover domains** — Tavily finds relevant websites
4. **➤ Domain selection** *(human-in-the-loop)*
5. **Discover links** — site-scoped search for pages & PDFs
6. **Dedup pre-check** — skip sources already in Pinecone
7. **➤ Source selection** *(human-in-the-loop)*
8. **Extract content** — Tavily Extract for web, PyMuPDF/OCR for PDFs
9. **Clean content** — strip boilerplate, normalize
10. **Process tables** — LLM summarizes large tables
11. **Final dedup** — last check before embedding
12. **Chunk content** — split into embedding-ready chunks
13. **Embed & upload** — generate vectors, upsert to Pinecone
14. **Update source registry** — track indexed sources
15. **Completion report** — summary statistics

## Chat Engine (LangGraph)

Two graphs power the chat feature:

- **Global chat:** `memory → query_rewriter → generator`
- **KB chat:** `ingestion → memory → query_rewriter → retrieval → controller → style_selector → generator`

The KB generator uses a **token budget** split roughly across chat history (10–15%), retrieved content (40–50%), and the response (40–50%). Agent behaviors are defined as YAML prompts in `app/chat/prompts/`.
