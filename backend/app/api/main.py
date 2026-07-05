import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import require_api_key
from app.api.routes import export, runs, review, streaming
from app.config import get_settings
from app.db.session import create_tables

# ── Structured logging setup ──────────────────────────────────────────────────
structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    logger_factory=structlog.stdlib.LoggerFactory(),
)
logging.basicConfig(level=logging.INFO)
logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: create DB tables, warm embedding model. Shutdown: nothing needed."""
    settings = get_settings()
    logger.info("Starting up", app=settings.app_name, debug=settings.debug)

    await create_tables()

    # warm the embedding model so the first request isn't slow
    try:
        from app.services.embeddings import get_embedding_model
        get_embedding_model()
        logger.info("Embedding model loaded")
    except Exception as exc:
        logger.warning("Embedding model warm-up failed (non-fatal)", error=str(exc))

    yield
    logger.info("Shutting down")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # all routes require API key auth
    auth_dep = [Depends(require_api_key)]
    app.include_router(runs.router, dependencies=auth_dep)
    app.include_router(review.router, dependencies=auth_dep)
    app.include_router(streaming.router, dependencies=auth_dep)
    app.include_router(export.router, dependencies=auth_dep)

    @app.get("/health", tags=["health"], include_in_schema=False)
    async def health():
        return {"status": "ok", "app": settings.app_name}

    return app


app = create_app()
