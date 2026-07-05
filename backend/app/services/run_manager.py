import asyncio
import json
import logging
from datetime import datetime

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import CitationModel, ReportModel, RunModel
from app.graph.checkpointer import get_checkpointer
from app.graph.graph import build_graph
from app.graph.state import ReviewDecision, RunStatus
from app.services.cost_tracker import summarize_run_cost

logger = logging.getLogger(__name__)

# Redis pub/sub channel prefix for SSE streaming
_CHANNEL_PREFIX = "run:events:"


async def create_run(topic: str, db: AsyncSession) -> RunModel:
    """Persist a new run record and return it."""
    run = RunModel(topic=topic, status=RunStatus.PENDING)
    db.add(run)
    await db.flush()
    await db.refresh(run)
    return run


async def execute_run(run_id: str, topic: str) -> None:
    """
    Background task: builds the graph, streams events via Redis pub/sub,
    and persists the final state to Postgres.
    Called from FastAPI BackgroundTasks — runs outside the request lifecycle.
    """
    from app.db.session import _get_session_factory
    session_factory = _get_session_factory()

    checkpointer = await get_checkpointer()
    graph = build_graph(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": run_id}}

    redis_client = await _get_redis()

    try:
        async with session_factory() as db:
            await _update_run_status(db, run_id, RunStatus.PLANNING)

        async for event in graph.astream(
            {"run_id": run_id, "topic": topic},
            config=config,
        ):
            node_name = next(iter(event))
            node_output = event[node_name]
            if isinstance(node_output, dict):
                await _publish_event(redis_client, run_id, {
                    "type": "node_complete",
                    "node": node_name,
                    "status": node_output.get("status", ""),
                    "timestamp": datetime.utcnow().isoformat(),
                })

        # graph paused at human_review interrupt — persist state snapshot
        snapshot = await graph.aget_state(config)
        state_values = snapshot.values if snapshot else {}

        async with session_factory() as db:
            await _persist_results(db, run_id, state_values)

        # determine what event to publish based on final state
        final_status = state_values.get("status", "") if isinstance(state_values, dict) else getattr(state_values, "status", "")
        if hasattr(final_status, "value"):
            final_status = final_status.value

        if final_status == RunStatus.COMPLETE:
            await _publish_event(redis_client, run_id, {
                "type": "complete",
                "run_id": run_id,
                "timestamp": datetime.utcnow().isoformat(),
            })
        else:
            await _publish_event(redis_client, run_id, {
                "type": "awaiting_review",
                "run_id": run_id,
                "timestamp": datetime.utcnow().isoformat(),
            })

    except Exception as exc:
        logger.exception("Run %s failed: %s", run_id, exc)
        async with session_factory() as db:
            await _update_run_status(db, run_id, RunStatus.FAILED, error=str(exc))
        await _publish_event(redis_client, run_id, {
            "type": "error",
            "error": str(exc),
            "timestamp": datetime.utcnow().isoformat(),
        })
    finally:
        await redis_client.aclose()


async def submit_review(
    run_id: str,
    decision: ReviewDecision,
    notes: str,
    sections: list[str],
    db: AsyncSession,
) -> None:
    """
    Resumes the interrupted graph with the human's review decision.
    Injects the decision into state then streams the remainder of the graph.
    """
    checkpointer = await get_checkpointer()
    graph = build_graph(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": run_id}}

    # Build revision request if needed and inject decision into state
    state_update: dict = {"review_decision": decision}
    if decision == ReviewDecision.REVISION_REQUESTED and notes:
        from app.graph.state import RevisionRequest
        snapshot = await graph.aget_state(config)
        existing = snapshot.values.get("revision_requests", []) if snapshot else []
        revision = RevisionRequest(
            reviewer_notes=notes,
            sections_to_revise=sections,
        )
        state_update["revision_requests"] = existing + [revision.model_dump()]

    await graph.aupdate_state(config, state_update, as_node="human_review")

    redis_client = await _get_redis()
    try:
        async for event in graph.astream(None, config=config):
            node_name = next(iter(event))
            node_output = event[node_name]
            if isinstance(node_output, dict):
                await _publish_event(redis_client, run_id, {
                    "type": "node_complete",
                    "node": node_name,
                    "status": node_output.get("status", ""),
                    "timestamp": datetime.utcnow().isoformat(),
                })

        snapshot = await graph.aget_state(config)
        state_values = snapshot.values if snapshot else {}
        await _persist_results(db, run_id, state_values)

        await _publish_event(redis_client, run_id, {
            "type": "complete",
            "run_id": run_id,
            "timestamp": datetime.utcnow().isoformat(),
        })
    finally:
        await redis_client.aclose()


async def stream_run_events(run_id: str):
    """
    Async generator that yields SSE-formatted strings from Redis pub/sub.
    Used by the SSE endpoint — yields until the run completes or errors.
    """
    redis_client = await _get_redis()
    pubsub = redis_client.pubsub()
    channel = f"{_CHANNEL_PREFIX}{run_id}"

    try:
        await pubsub.subscribe(channel)
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            data = message["data"]
            if isinstance(data, bytes):
                data = data.decode()
            yield f"data: {data}\n\n"
            parsed = json.loads(data)
            if parsed.get("type") in ("complete", "error", "awaiting_review"):
                break
    finally:
        await pubsub.unsubscribe(channel)
        await redis_client.aclose()


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _publish_event(redis_client, run_id: str, payload: dict) -> None:
    channel = f"{_CHANNEL_PREFIX}{run_id}"
    await redis_client.publish(channel, json.dumps(payload))


async def _update_run_status(
    db: AsyncSession, run_id: str, status: RunStatus, error: str | None = None
) -> None:
    from sqlalchemy import update
    await db.execute(
        update(RunModel)
        .where(RunModel.id == run_id)
        .values(status=status, error=error, updated_at=datetime.utcnow())
    )
    await db.commit()


async def _persist_results(db: AsyncSession, run_id: str, state_values: dict) -> None:
    """Write final report + citations to Postgres and update run record."""
    from sqlalchemy import select, update

    # Normalize state values - LangGraph may return Pydantic models or dicts
    def _get(obj, key, default=None):
        if isinstance(obj, dict):
            return obj.get(key, default)
        return getattr(obj, key, default)

    status = _get(state_values, "status", RunStatus.AWAITING_REVIEW)
    if hasattr(status, "value"):
        status = status.value

    token_usage_raw = _get(state_values, "token_usage", [])
    # Normalize token_usage items to objects with .agent, .prompt_tokens, .completion_tokens
    class _TU:
        def __init__(self, d):
            self.agent = d.get("agent", "") if isinstance(d, dict) else getattr(d, "agent", "")
            self.prompt_tokens = d.get("prompt_tokens", 0) if isinstance(d, dict) else getattr(d, "prompt_tokens", 0)
            self.completion_tokens = d.get("completion_tokens", 0) if isinstance(d, dict) else getattr(d, "completion_tokens", 0)
    token_usage = [_TU(u) for u in token_usage_raw]
    cost_summary = summarize_run_cost(run_id, token_usage)

    await db.execute(
        update(RunModel)
        .where(RunModel.id == run_id)
        .values(
            status=status,
            updated_at=datetime.utcnow(),
            total_prompt_tokens=cost_summary.total_prompt_tokens,
            total_completion_tokens=cost_summary.total_completion_tokens,
            total_cost_usd=cost_summary.total_cost_usd,
            state_snapshot=_safe_snapshot(state_values),
        )
    )

    # upsert report
    result = await db.execute(select(ReportModel).where(ReportModel.run_id == run_id))
    report = result.scalar_one_or_none()

    if report is None:
        report = ReportModel(run_id=run_id)
        db.add(report)

    report.draft = _get(state_values, "report_draft", "")
    report.final = _get(state_values, "report_final", "")
    report.sections = _get(state_values, "report_sections", {}) or {}
    report.qa_feedback = _get(state_values, "qa_feedback", "")
    report.revision_count = _get(state_values, "revision_count", 0)
    review = _get(state_values, "review_decision")
    report.review_decision = review.value if hasattr(review, "value") else review
    report.updated_at = datetime.utcnow()

    await db.flush()

    # upsert citations
    for c in _get(state_values, "all_citations", []):
        cit_id = c.get("id") if isinstance(c, dict) else getattr(c, "id", None)
        if not cit_id:
            continue
        existing = await db.get(CitationModel, cit_id)
        if existing is None:
            db.add(CitationModel(
                id=cit_id,
                report_id=report.id,
                url=c.get("url", "") if isinstance(c, dict) else getattr(c, "url", ""),
                title=c.get("title", "") if isinstance(c, dict) else getattr(c, "title", ""),
                snippet=c.get("snippet", "") if isinstance(c, dict) else getattr(c, "snippet", ""),
                source_type=c.get("source_type", "web") if isinstance(c, dict) else getattr(c, "source_type", "web"),
                credibility_score=c.get("credibility_score", 0.5) if isinstance(c, dict) else getattr(c, "credibility_score", 0.5),
            ))

    await db.commit()


def _safe_snapshot(state_values) -> dict:
    """Convert state to a JSON-serializable dict for storage."""
    import json
    try:
        if hasattr(state_values, "model_dump"):
            return json.loads(state_values.model_dump_json())
        if isinstance(state_values, dict):
            return json.loads(json.dumps(state_values, default=str))
        return {}
    except Exception:
        return {}


async def _get_redis():
    return await aioredis.from_url(
        get_settings().redis_url, encoding="utf-8", decode_responses=False
    )
