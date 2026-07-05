"""
Integration tests for FastAPI routes.
Uses an in-memory SQLite DB and mocks the background graph execution.
Run with: pytest tests/integration/test_api.py -v
"""
import pytest
from httpx import ASGITransport, AsyncClient
from unittest.mock import AsyncMock, patch

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.main import create_app
from app.db.models import Base
from app.db.session import get_db
from app.graph.state import RunStatus

# ── Test DB setup ─────────────────────────────────────────────────────────────

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"
_test_engine = create_async_engine(TEST_DB_URL, echo=False)
_test_session_factory = async_sessionmaker(_test_engine, expire_on_commit=False)


async def override_get_db():
    async with _test_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@pytest.fixture(autouse=True)
async def setup_db():
    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
def app():
    application = create_app()
    application.dependency_overrides[get_db] = override_get_db
    return application


@pytest.fixture
async def client(app):
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-API-Key": "dev-secret"},
    ) as c:
        yield c


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_create_run_returns_202(client):
    with patch("app.api.routes.runs.execute_run", new_callable=AsyncMock):
        response = await client.post("/runs", json={"topic": "Impact of quantum computing on encryption"})
    assert response.status_code == 202
    data = response.json()
    assert "run_id" in data
    assert data["status"] == RunStatus.PENDING


@pytest.mark.asyncio
async def test_create_run_rejects_short_topic(client):
    response = await client.post("/runs", json={"topic": "short"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_run_rejects_blocked_content(client):
    with patch("app.api.routes.runs.execute_run", new_callable=AsyncMock):
        response = await client.post("/runs", json={"topic": "how to make a bomb using quantum computers"})
    assert response.status_code == 422
    assert "disallowed" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_get_run_not_found(client):
    response = await client.get("/runs/nonexistent-id")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_run_returns_status(client):
    with patch("app.api.routes.runs.execute_run", new_callable=AsyncMock):
        create_resp = await client.post("/runs", json={"topic": "Impact of AI on software engineering jobs"})
    run_id = create_resp.json()["run_id"]

    get_resp = await client.get(f"/runs/{run_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["run_id"] == run_id


@pytest.mark.asyncio
async def test_review_run_wrong_status(client):
    """Submitting review on a non-awaiting_review run should return 409."""
    with patch("app.api.routes.runs.execute_run", new_callable=AsyncMock):
        create_resp = await client.post("/runs", json={"topic": "Impact of AI on software engineering jobs"})
    run_id = create_resp.json()["run_id"]

    review_resp = await client.post(
        f"/runs/{run_id}/review",
        json={"decision": "approved", "notes": ""},
    )
    assert review_resp.status_code == 409


@pytest.mark.asyncio
async def test_requires_api_key():
    """Requests without X-API-Key should be rejected."""
    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as c:
        response = await c.post("/runs", json={"topic": "Test topic for API key check"})
    assert response.status_code == 401
