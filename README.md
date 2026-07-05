# Multi-Agent Research Report Generation System

A production-grade multi-agent system that researches any topic and generates a structured, cited report — with human-in-the-loop review before finalizing.

Built with **LangGraph** for agent orchestration, **FastAPI** for the API layer, **Next.js 14** for the UI, and **Ollama** for fully local LLM inference (no API keys required by default).

---

## How It Works

Submit a research topic. A pipeline of specialized AI agents takes over:

1. **Supervisor** — decomposes the topic into 3–5 focused sub-questions
2. **Researcher(s)** — run in parallel; each queries DuckDuckGo/Tavily for live web results and ChromaDB for previously ingested knowledge
3. **Critic** — cross-references all findings, flags contradictions, and scores overall confidence (0–1)
4. **Writer** — synthesizes a structured markdown report with inline citations
5. **QA** — scores the report (0–1); loops back to Writer if score < 0.7
6. **Human Review** — the graph pauses here; you read the draft, then approve or request revisions with notes
7. **Export** — download the finalized report as PDF or DOCX

```
User → FastAPI → LangGraph Pipeline
                      │
          ┌───────────┼────────────────────┐
          ▼           ▼                    ▼
      Supervisor  Researcher(s)         Critic
      (planning)  (web + KB search)   (fact-check)
                      │
               Writer → QA ──(fail)──► Writer
                              │
                           (pass)
                              ▼
                       Human Review ──(revision)──► Writer
                              │
                           (approve)
                              ▼
                      Export (PDF / DOCX)
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Agent orchestration | [LangGraph](https://github.com/langchain-ai/langgraph) |
| API | FastAPI + uvicorn |
| LLM (default) | Ollama — `llama3.2:3b` (local, free) |
| LLM (optional) | OpenAI `gpt-4o-mini` or Anthropic `claude-3-5-sonnet` |
| Web search | DuckDuckGo (free) or Tavily (better quality) |
| Vector store | ChromaDB + `sentence-transformers/all-MiniLM-L6-v2` |
| Database | PostgreSQL (runs + reports + citations) |
| State checkpointing | Redis (LangGraph checkpoint + SSE pub/sub) |
| Frontend | Next.js 14 App Router + Tailwind CSS |
| Export | WeasyPrint (PDF) + python-docx (DOCX) |
| Observability | Langfuse (self-hosted, optional) |

---

## Project Structure

```
├── backend/
│   ├── app/
│   │   ├── agents/          # supervisor, researcher, critic, writer, qa, human_review
│   │   ├── api/
│   │   │   ├── routes/      # runs, review, streaming (SSE), export
│   │   │   ├── auth.py      # X-API-Key header + query param auth
│   │   │   ├── main.py      # FastAPI app factory + lifespan
│   │   │   └── schemas.py   # Pydantic request/response models
│   │   ├── db/
│   │   │   ├── models.py    # RunModel, ReportModel, CitationModel (SQLAlchemy)
│   │   │   └── session.py   # async engine + session factory
│   │   ├── graph/
│   │   │   ├── graph.py     # LangGraph StateGraph definition + routing
│   │   │   ├── state.py     # ResearchState Pydantic model
│   │   │   └── checkpointer.py  # Redis checkpointer (falls back to MemorySaver)
│   │   ├── services/
│   │   │   ├── llm.py       # Ollama / OpenAI / Anthropic builder
│   │   │   ├── chroma.py    # ChromaDB async client singleton
│   │   │   ├── embeddings.py    # sentence-transformers wrapper
│   │   │   ├── run_manager.py   # execute_run, submit_review, stream_run_events
│   │   │   ├── guardrails.py    # PII scrubbing + content moderation
│   │   │   └── cost_tracker.py  # token usage + cost estimation
│   │   ├── tools/
│   │   │   ├── search.py    # DuckDuckGo / Tavily web search
│   │   │   ├── retrieval.py # ChromaDB semantic search
│   │   │   ├── ingestion.py # chunk + embed + upsert into ChromaDB
│   │   │   ├── export.py    # PDF (WeasyPrint) + DOCX (python-docx) export
│   │   │   └── report.css   # PDF stylesheet
│   │   └── config.py        # Settings (YAML + env vars via pydantic-settings)
│   ├── tests/
│   │   ├── test_graph_smoke.py      # end-to-end graph test (mocked LLM)
│   │   ├── unit/test_tools.py       # search, retrieval, guardrails, cost tracker
│   │   ├── unit/test_export.py      # PDF/DOCX export unit tests
│   │   └── integration/test_api.py  # FastAPI route integration tests
│   └── pyproject.toml
├── frontend/
│   ├── app/
│   │   ├── page.tsx                  # Home — topic submission form
│   │   └── runs/[id]/
│   │       ├── page.tsx              # Run status — agent graph + live events + report
│   │       └── review/page.tsx       # Human review — approve or request revisions
│   ├── components/
│   │   ├── AgentGraph.tsx    # Visual pipeline with live node states
│   │   ├── ProgressFeed.tsx  # SSE live event log
│   │   ├── ReportViewer.tsx  # Markdown report + citation badges + export buttons
│   │   └── ReviewPanel.tsx   # Approve / revision request form
│   ├── lib/api.ts            # API client + useRunStream SSE hook
│   └── types/index.ts        # Shared TypeScript types
├── config/
│   ├── default.yaml          # Docker config (service hostnames)
│   └── local.yaml            # Local dev config (localhost URLs)
├── infra/
│   ├── docker-compose.yml          # Full stack
│   └── docker-compose.override.yml # Dev overrides (hot reload, volume mounts)
├── .env.example
├── .env                      # Your local env (git-ignored in production)
└── Makefile                  # Convenience commands
```

---

## Quick Start (Docker — recommended)

### Prerequisites
- Docker Desktop with Compose v2
- 8 GB RAM minimum (Ollama + llama3.2:3b needs ~4 GB)

```bash
# 1. Clone
git clone https://github.com/atharvakanchan25/Multi-Agent-Research-Report-Generation-System.git
cd Multi-Agent-Research-Report-Generation-System

# 2. Copy env
cp .env.example .env

# 3. Start all services (API, frontend, postgres, redis, chromadb, ollama)
make up

# 4. Pull the LLM model — one-time ~2 GB download
make pull-model

# 5. Open the app
# UI:      http://localhost:3000
# API docs: http://localhost:8000/docs
```

---

## Local Dev (hot reload)

Run infrastructure in Docker, app code directly on your machine.

### Prerequisites
- Python 3.11+
- Node.js 20+
- Docker Desktop

```bash
# 1. Start only postgres, redis, chromadb, ollama
make infra-only

# 2. Pull the model
docker compose -f infra/docker-compose.yml exec ollama ollama pull llama3.2:3b

# 3. Install backend
make install-backend

# 4. Install frontend
make install-frontend

# 5. Run backend (uses config/local.yaml — localhost URLs)
make dev-backend        # http://localhost:8000/docs

# 6. Run frontend (new terminal)
make dev-frontend       # http://localhost:3000
```

The `make dev-backend` command sets `LOCAL_CONFIG=local` which loads `config/local.yaml` instead of `config/default.yaml`, switching all service URLs from Docker hostnames to `localhost`.

---

## Configuration

### LLM Provider

Edit `config/default.yaml` (Docker) or `config/local.yaml` (local dev):

```yaml
# Default — Ollama (free, fully local)
llm:
  provider: ollama
  model: llama3.2:3b
  base_url: http://localhost:11434   # or http://ollama:11434 in Docker

# Switch to OpenAI
llm:
  provider: openai
  model: gpt-4o-mini
# Add to .env: OPENAI_API_KEY=sk-...

# Switch to Anthropic
llm:
  provider: anthropic
  model: claude-3-5-sonnet-20241022
# Add to .env: ANTHROPIC_API_KEY=sk-ant-...
```

### Search Provider

```yaml
search:
  primary: duckduckgo   # free, no key needed
  # primary: tavily     # higher quality — add TAVILY_API_KEY to .env
                        # free tier: 1000 searches/month at https://tavily.com
```

### Agent Tuning

```yaml
agents:
  max_research_agents: 3   # parallel researcher cap
  max_iterations: 5        # QA retry limit before forcing human review
  retry_attempts: 3        # per-subtask retry on failure
  retry_backoff_seconds: 2 # exponential backoff base
```

---

## API Reference

All endpoints require `X-API-Key: dev-secret` header (or `?api_key=dev-secret` for SSE).  
Change `API_KEY` in `.env` for production.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/runs` | Start a research run |
| `GET` | `/runs/{id}` | Get run status, report, and citations |
| `GET` | `/runs/{id}/stream` | SSE live event stream |
| `POST` | `/runs/{id}/review` | Submit human review decision |
| `GET` | `/runs/{id}/export/pdf` | Download PDF report |
| `GET` | `/runs/{id}/export/docx` | Download DOCX report |

### POST /runs

```json
{ "topic": "Impact of quantum computing on current encryption standards" }
```

Returns `202` immediately with `run_id`. Use `/stream` or poll `/runs/{id}` for progress.

### POST /runs/{id}/review

```json
{
  "decision": "approved",
  "notes": "",
  "sections_to_revise": []
}
```

Or to request revisions:

```json
{
  "decision": "revision_requested",
  "notes": "The findings section needs more detail on post-quantum algorithms.",
  "sections_to_revise": ["Findings", "Analysis"]
}
```

### Run Status Values

| Status | Meaning |
|--------|---------|
| `pending` | Run created, not started |
| `planning` | Supervisor decomposing topic |
| `researching` | Researcher agents running in parallel |
| `verifying` | Critic fact-checking findings |
| `writing` | Writer generating report draft |
| `qa` | QA agent reviewing report |
| `awaiting_review` | Paused — waiting for human decision |
| `revising` | Writer revising based on human feedback |
| `complete` | Report approved and finalized |
| `failed` | Run failed — check `error` field |

---

## Services & Ports

| Service | Port | Notes |
|---------|------|-------|
| Frontend (Next.js) | 3000 | UI |
| Backend (FastAPI) | 8000 | REST API + SSE |
| PostgreSQL | 5432 | Runs, reports, citations |
| Redis | 6379 | LangGraph checkpointer + SSE pub/sub |
| ChromaDB | 8001 | Vector knowledge base (mapped from internal 8000) |
| Ollama | 11434 | Local LLM inference |
| Langfuse | 3001 | Observability dashboard (optional) |

---

## Guardrails

Input is validated before entering the graph:

- **Length** — max 2000 characters (configurable)
- **PII scrubbing** — emails, phone numbers, SSNs, card numbers replaced with placeholders
- **Content moderation** — blocked terms list (configurable in `guardrails.py`)

---

## Export Formats

Both formats include:
- Cover page (title, date, confidence score)
- Full report body (markdown → formatted)
- Contradiction and low-confidence callout boxes
- Numbered bibliography with source-type badges (web / knowledge base)
- Run metadata table (model, token usage, estimated cost)

**PDF** — rendered via WeasyPrint with a custom CSS stylesheet (`tools/report.css`)  
**DOCX** — built via python-docx with styles, hyperlinks, and a metadata table

---

## Running Tests

```bash
cd backend

# All tests
pytest tests/ -v

# Specific suites
pytest tests/test_graph_smoke.py -v        # end-to-end graph (mocked LLM, no services needed)
pytest tests/unit/ -v                      # tools, guardrails, cost tracker, export
pytest tests/integration/test_api.py -v   # API routes (in-memory SQLite, no services needed)
```

The smoke test and unit tests require no running services — all external dependencies are mocked.

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `API_KEY` | `dev-secret-change-in-production` | API authentication key |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/research` | PostgreSQL connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `OPENAI_API_KEY` | _(empty)_ | Required only if `provider: openai` |
| `ANTHROPIC_API_KEY` | _(empty)_ | Required only if `provider: anthropic` |
| `TAVILY_API_KEY` | _(empty)_ | Required only if `search.primary: tavily` |
| `LANGFUSE_PUBLIC_KEY` | _(empty)_ | Optional — Langfuse observability |
| `LANGFUSE_SECRET_KEY` | _(empty)_ | Optional — Langfuse observability |
| `LOCAL_CONFIG` | `default` | Set to `local` to load `config/local.yaml` |

---

## Makefile Commands

```bash
make up              # Build and start full Docker stack
make down            # Stop all containers
make logs            # Tail API + frontend logs
make pull-model      # Pull llama3.2:3b into Ollama container

make infra-only      # Start only postgres, redis, chromadb, ollama
make install-backend # pip install -e ".[dev]" in backend/
make install-frontend# npm install in frontend/
make dev-backend     # uvicorn with hot reload (LOCAL_CONFIG=local)
make dev-frontend    # next dev
```
