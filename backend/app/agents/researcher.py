import asyncio
import logging
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings
from app.graph.state import Citation, ResearchState, RunStatus, SubTask, SubTaskStatus
from app.services.llm import get_llm_for_agent
from app.tools.ingestion import ingest_search_results
from app.tools.retrieval import format_retrieval_for_llm, vector_search
from app.tools.search import format_results_for_llm, web_search

logger = logging.getLogger(__name__)

_SYSTEM = """You are a research specialist. Given a research question and search results,
write a thorough, factual answer (2-4 paragraphs). Cite your sources inline as [1], [2], etc.
Be precise and avoid speculation. If sources are insufficient, say so explicitly."""


async def researcher_node(state: ResearchState) -> dict:
    """Runs all pending subtasks in parallel (fan-out/fan-in)."""
    pending = [t for t in state.subtasks if t.status == SubTaskStatus.PENDING]
    if not pending:
        return {"status": RunStatus.VERIFYING}

    results = await asyncio.gather(
        *[_research_subtask(t, state.run_id) for t in pending],
        return_exceptions=True,
    )

    updated_subtasks = list(state.subtasks)
    for task, result in zip(pending, results):
        idx = next(i for i, t in enumerate(updated_subtasks) if t.id == task.id)
        updated = updated_subtasks[idx].model_copy()
        if isinstance(result, Exception):
            logger.error("Subtask %s failed: %s", task.id, result)
            updated = updated.model_copy(update={
                "status": SubTaskStatus.FAILED,
                "error": str(result),
            })
        else:
            updated = updated.model_copy(update={
                "findings": result["findings"],
                "citations": result["citations"],
                "status": SubTaskStatus.COMPLETE,
            })
        updated_subtasks[idx] = updated

    all_citations = [c for t in updated_subtasks for c in t.citations]
    state.log_step("researcher", "all_subtasks_done", f"{len(updated_subtasks)} tasks")

    return {
        "subtasks": updated_subtasks,
        "all_citations": all_citations,
        "status": RunStatus.VERIFYING,
        "agent_trace": state.agent_trace,
    }


async def _research_subtask(task: SubTask, run_id: str) -> dict[str, Any]:
    """Research a single subtask with retry + exponential backoff."""
    cfg = get_settings().agents

    for attempt in range(cfg.retry_attempts):
        try:
            context, citations = await _fetch_sources(task.question, run_id)
            findings = await _synthesize(task.question, context)
            return {"findings": findings, "citations": citations}
        except Exception as exc:
            if attempt < cfg.retry_attempts - 1:
                wait = cfg.retry_backoff_seconds * (2 ** attempt)
                logger.warning("Subtask %s attempt %d failed, retrying in %ds: %s",
                               task.id, attempt + 1, wait, exc)
                await asyncio.sleep(wait)
            else:
                raise


async def _fetch_sources(question: str, run_id: str) -> tuple[str, list[Citation]]:
    kb_results, web_results = await asyncio.gather(
        vector_search(question, n_results=3),
        web_search(question),
        return_exceptions=True,
    )

    if isinstance(kb_results, Exception):
        logger.warning("Vector retrieval failed: %s", kb_results)
        kb_results = []
    if isinstance(web_results, Exception):
        logger.warning("Web search failed: %s", web_results)
        web_results = []

    if web_results:
        asyncio.create_task(ingest_search_results(web_results, run_id=run_id))

    citations: list[Citation] = []
    for r in web_results:
        citations.append(Citation(
            url=r.url,
            title=r.title,
            snippet=r.snippet[:300],
            source_type="web",
            credibility_score=min(r.score, 1.0),
        ))
    for r in kb_results:
        citations.append(Citation(
            url=r.url,
            title=r.title,
            snippet=r.chunk[:300],
            source_type="vector_store",
            credibility_score=max(0.0, 1.0 - r.distance),
        ))

    context_parts = []
    if web_results:
        context_parts.append(format_results_for_llm(web_results))
    if kb_results:
        context_parts.append(format_retrieval_for_llm(kb_results))

    return "\n\n".join(context_parts) or "No sources found.", citations


async def _synthesize(question: str, context: str) -> str:
    llm = get_llm_for_agent("researcher")
    response = await llm.ainvoke([
        SystemMessage(content=_SYSTEM),
        HumanMessage(content=f"Question: {question}\n\nSources:\n{context}"),
    ])
    return response.content
