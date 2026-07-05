.PHONY: up down logs pull-model install-frontend install-backend dev-backend dev-frontend

# ── Docker (full stack) ───────────────────────────────────────────────────────
up:
	docker compose -f infra/docker-compose.yml up --build -d

down:
	docker compose -f infra/docker-compose.yml down

logs:
	docker compose -f infra/docker-compose.yml logs -f api frontend

# Pull the default Ollama model after containers start
pull-model:
	docker compose -f infra/docker-compose.yml exec ollama ollama pull llama3.2:3b

# ── Local dev (no Docker for app code) ───────────────────────────────────────
# Requires: postgres, redis, chromadb, ollama running via Docker
infra-only:
	docker compose -f infra/docker-compose.yml up -d postgres redis chromadb ollama

install-backend:
	cd backend && pip install -e ".[dev]"

install-frontend:
	cd frontend && npm install

dev-backend:
	cd backend && LOCAL_CONFIG=local uvicorn app.api.main:app --host 0.0.0.0 --port 8000 --reload

dev-frontend:
	cd frontend && npm run dev
