# Multi-Agent Research Report Generation System

A production-grade multi-agent system that researches any topic and generates a structured, cited report — with human-in-the-loop review before finalizing.

![Workflow](https://github.com/user-attachments/assets/77fec1ca-78b2-495a-aa81-91a21ea87a74)

## Architecture

```
User → FastAPI → LangGraph Pipeline → PostgreSQL + Redis + ChromaDB
                     │
         ┌───────────┼───────────────────┐
         ▼           ▼                   ▼
     Supervisor  Researcher(s)        Critic
     (planning)  (web + KB search)  (fact-check)
                     │
              Writer → QA → [Human Review] → Export (PDF/DOCX)
```

**Stack:** FastAPI · LangGraph · Ollama (local LLM) · PostgreSQL · Redis · ChromaDB · Next.js 14

---

## Quick Start (Docker — recommended)

### Prerequisites
- Docker Desktop with Compose v2
- 8 GB RAM minimum (for Ollama + llama3.2:3b)

```bash
# 1. Clone and enter the project
git clone <repo-url>
cd Multi-Agent-Research-Report-Generation-System

# 2. Copy env file
cp .env.example .env

# 3. Start all services
make up
# or: docker compose -f infra/docker-compose.yml up --build -d

# 4. Pull the LLM model (first time only — ~2 GB download)
make pull-model
# or: docker compose -f infra/docker-compose.yml exec ollama ollama pull llama3.2:3b

# 5. Open the app
open http://localhost:3000
# API docs: http://localhost:8000/docs
```

---

## Local Dev (hot reload)

Run only infrastructure in Docker, app code on your machine.

### Prerequisites
- Python 3.11+
- Node.js 20+
- Docker Desktop (for postgres, redis, chromadb, ollama)

```bash
# 1. Start infrastructure only
make infra-only

# 2. Pull Ollama model
docker compose -f infra/docker-compose.yml exec ollama ollama pull llama3.2:3b

# 3. Install backend deps
make install-backend

# 4. Install frontend deps
make install-frontend

# 5. Start backend (uses config/local.yaml — localhost URLs)
make dev-backend

# 6. Start frontend (in a new terminal)
make dev-frontend
```

App: http://localhost:3000 | API: http://localhost:8000/docs

---

## Configuration

### LLM Provider

Edit `config/default.yaml` (Docker) or `config/local.yaml` (local dev):

```yaml
# Use Ollama (default, free, local)
llm:
  provider: ollama
  model: llama3.2:3b
  base_url: http://localhost:11434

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
  # primary: tavily     # better quality, add TAVILY_API_KEY to .env
```

---

## How It Works

1. **Submit a topic** on the home page (min 10 chars)
2. **Supervisor** decomposes it into 3–5 sub-questions
3. **Researcher agents** run in parallel — web search (DuckDuckGo/Tavily) + ChromaDB knowledge base
4. **Critic** fact-checks findings and scores confidence
5. **Writer** synthesizes a structured markdown report with citations
6. **QA** reviews completeness — loops back to Writer if score < 0.7
7. **Human Review** — you approve or request revisions with notes
8. **Export** the final report as PDF or DOCX

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/runs` | Start a research run |
| `GET` | `/runs/{id}` | Get run status + report |
| `GET` | `/runs/{id}/stream` | SSE live event stream |
| `POST` | `/runs/{id}/review` | Submit human review decision |
| `GET` | `/runs/{id}/export/pdf` | Download PDF report |
| `GET` | `/runs/{id}/export/docx` | Download DOCX report |

All endpoints require `X-API-Key: dev-secret` header (set `API_KEY` in `.env` for production).

---

## Services & Ports

| Service | Port | Description |
|---------|------|-------------|
| Frontend | 3000 | Next.js UI |
| Backend API | 8000 | FastAPI |
| PostgreSQL | 5432 | Run + report storage |
| Redis | 6379 | Checkpointer + SSE pub/sub |
| ChromaDB | 8001 | Vector knowledge base |
| Ollama | 11434 | Local LLM inference |
| Langfuse | 3001 | Observability (optional) |

---

## Running Tests

```bash
cd backend
pytest tests/ -v
```
