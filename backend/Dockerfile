FROM python:3.11-slim AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# system deps for WeasyPrint (PDF export) and psycopg
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangoft2-1.0-0 libgdk-pixbuf2.0-0 \
    libffi-dev libcairo2 libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

# ── deps layer (cached unless pyproject.toml changes) ────────────────────────
FROM base AS deps
COPY pyproject.toml .
RUN pip install hatchling && pip install -e ".[dev]"

# ── final image ───────────────────────────────────────────────────────────────
FROM deps AS final
COPY . .

# non-root user for security
RUN adduser --disabled-password --gecos "" appuser && chown -R appuser /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
