import logging
from dataclasses import dataclass

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    url: str
    title: str
    snippet: str
    score: float = 1.0  # relevance score (Tavily provides this; DDG defaults to 1.0)


async def web_search(query: str, max_results: int | None = None) -> list[SearchResult]:
    """
    Search the web. Tries Tavily first (if API key configured), falls back to DuckDuckGo.
    Returns a normalized list of SearchResult regardless of provider.
    """
    cfg = get_settings().search
    n = max_results or cfg.max_results

    if cfg.primary == "tavily" and get_settings().tavily_api_key:
        try:
            return await _tavily_search(query, n)
        except Exception as exc:
            logger.warning("Tavily search failed, falling back to DuckDuckGo: %s", exc)

    return await _duckduckgo_search(query, n)


async def _tavily_search(query: str, n: int) -> list[SearchResult]:
    from tavily import AsyncTavilyClient
    client = AsyncTavilyClient(api_key=get_settings().tavily_api_key)
    response = await client.search(
        query=query,
        max_results=n,
        search_depth="advanced",
        include_answer=False,
    )
    return [
        SearchResult(
            url=r["url"],
            title=r.get("title", ""),
            snippet=r.get("content", ""),
            score=r.get("score", 1.0),
        )
        for r in response.get("results", [])
    ]


async def _duckduckgo_search(query: str, n: int) -> list[SearchResult]:
    import asyncio
    from duckduckgo_search import DDGS

    def _sync_search() -> list[SearchResult]:
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=n):
                results.append(SearchResult(
                    url=r.get("href", ""),
                    title=r.get("title", ""),
                    snippet=r.get("body", ""),
                ))
        return results

    # DDGS is sync-only — run in thread pool to avoid blocking the event loop
    return await asyncio.get_event_loop().run_in_executor(None, _sync_search)


def format_results_for_llm(results: list[SearchResult]) -> str:
    """Format search results into a numbered string for LLM context."""
    if not results:
        return "No search results found."
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"[{i}] {r.title}\nURL: {r.url}\n{r.snippet}\n")
    return "\n".join(lines)
