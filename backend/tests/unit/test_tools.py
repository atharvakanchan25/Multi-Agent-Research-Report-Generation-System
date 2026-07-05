"""
Unit tests for tools and services.
No external services required — ChromaDB and search are mocked.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.tools.search import SearchResult, format_results_for_llm
from app.tools.retrieval import RetrievalResult, format_retrieval_for_llm
from app.services.guardrails import validate_and_sanitize, scrub_pii
from app.services.cost_tracker import calculate_cost, summarize_run_cost
from app.graph.state import TokenUsage


# ── Search ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_web_search_uses_duckduckgo_when_no_tavily_key():
    mock_results = [SearchResult(url="https://example.com", title="Test", snippet="Test snippet")]
    with (
        patch("app.tools.search.get_settings") as mock_cfg,
        patch("app.tools.search._duckduckgo_search", return_value=mock_results) as mock_ddg,
    ):
        mock_cfg.return_value.search.primary = "duckduckgo"
        mock_cfg.return_value.search.max_results = 5
        mock_cfg.return_value.tavily_api_key = ""

        from app.tools.search import web_search
        results = await web_search("test query")

        mock_ddg.assert_called_once()
        assert len(results) == 1
        assert results[0].url == "https://example.com"


@pytest.mark.asyncio
async def test_web_search_falls_back_to_duckduckgo_on_tavily_error():
    mock_results = [SearchResult(url="https://fallback.com", title="Fallback", snippet="...")]
    with (
        patch("app.tools.search.get_settings") as mock_cfg,
        patch("app.tools.search._tavily_search", side_effect=Exception("API error")),
        patch("app.tools.search._duckduckgo_search", return_value=mock_results),
    ):
        mock_cfg.return_value.search.primary = "tavily"
        mock_cfg.return_value.search.max_results = 5
        mock_cfg.return_value.tavily_api_key = "fake-key"

        from app.tools.search import web_search
        results = await web_search("test query")
        assert results[0].url == "https://fallback.com"


def test_format_results_for_llm_empty():
    assert "No search results" in format_results_for_llm([])


def test_format_results_for_llm_numbered():
    results = [
        SearchResult(url="https://a.com", title="A", snippet="Snippet A"),
        SearchResult(url="https://b.com", title="B", snippet="Snippet B"),
    ]
    formatted = format_results_for_llm(results)
    assert "[1]" in formatted
    assert "[2]" in formatted
    assert "Snippet A" in formatted


# ── Retrieval ─────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_vector_search_returns_empty_on_empty_collection():
    mock_collection = AsyncMock()
    mock_collection.count = AsyncMock(return_value=0)

    with patch("app.tools.retrieval.get_collection", return_value=mock_collection):
        from app.tools.retrieval import vector_search
        results = await vector_search("test query")
        assert results == []


@pytest.mark.asyncio
async def test_vector_search_returns_results():
    mock_collection = AsyncMock()
    mock_collection.count = AsyncMock(return_value=10)
    mock_collection.query = AsyncMock(return_value={
        "documents": [["chunk text"]],
        "metadatas": [[{"url": "https://kb.com", "title": "KB Doc", "source_type": "web"}]],
        "distances": [[0.15]],
    })

    with (
        patch("app.tools.retrieval.get_collection", return_value=mock_collection),
        patch("app.tools.retrieval.embed_query", return_value=[0.1] * 384),
    ):
        from app.tools.retrieval import vector_search
        results = await vector_search("test query", n_results=1)
        assert len(results) == 1
        assert results[0].url == "https://kb.com"
        assert results[0].distance == 0.15


def test_format_retrieval_for_llm_empty():
    assert format_retrieval_for_llm([]) == ""


# ── Guardrails ────────────────────────────────────────────────────────────────

def test_validate_empty_topic():
    result = validate_and_sanitize("")
    assert not result.valid
    assert "empty" in result.error.lower()


def test_validate_topic_too_long():
    result = validate_and_sanitize("x" * 3000)
    assert not result.valid
    assert "length" in result.error.lower()


def test_validate_blocked_content():
    result = validate_and_sanitize("how to make a bomb using household items")
    assert not result.valid
    assert "disallowed" in result.error.lower()


def test_validate_clean_topic():
    result = validate_and_sanitize("Impact of quantum computing on encryption")
    assert result.valid
    assert result.sanitized_input == "Impact of quantum computing on encryption"


def test_pii_scrub_email():
    result = scrub_pii("Contact john.doe@example.com for details")
    assert "<email>" in result
    assert "john.doe@example.com" not in result


def test_pii_scrub_phone():
    result = scrub_pii("Call me at 555-123-4567")
    assert "<phone>" in result


def test_pii_scrub_no_pii():
    text = "Quantum computing uses qubits for computation"
    assert scrub_pii(text) == text


# ── Cost Tracker ──────────────────────────────────────────────────────────────

def test_calculate_cost_ollama_is_free():
    cost = calculate_cost("ollama", prompt_tokens=10000, completion_tokens=5000)
    assert cost == 0.0


def test_calculate_cost_openai():
    cost = calculate_cost("openai/gpt-4o", prompt_tokens=1_000_000, completion_tokens=0)
    assert cost == 5.0


def test_summarize_run_cost():
    usage = [
        TokenUsage(agent="supervisor", prompt_tokens=500, completion_tokens=200),
        TokenUsage(agent="researcher", prompt_tokens=1000, completion_tokens=800),
    ]
    summary = summarize_run_cost("run-123", usage)
    assert summary.run_id == "run-123"
    assert summary.total_prompt_tokens == 1500
    assert summary.total_completion_tokens == 1000
    assert len(summary.by_agent) == 2
