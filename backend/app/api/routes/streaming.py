import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.db.models import RunModel
from app.db.session import get_db
from app.services.run_manager import stream_run_events

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/runs", tags=["streaming"])


@router.get("/{run_id}/stream")
async def stream_run(run_id: str, db: AsyncSession = Depends(get_db)):
    """
    Server-Sent Events endpoint. The client connects once and receives
    a stream of JSON events as each agent node completes.

    Event types:
      - node_complete  { node, status, timestamp }
      - awaiting_review { run_id, timestamp }
      - complete       { run_id, timestamp }
      - error          { error, timestamp }
    """
    result = await db.execute(select(RunModel).where(RunModel.id == run_id))
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id!r} not found.")

    return EventSourceResponse(
        stream_run_events(run_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # disable nginx buffering for SSE
        },
    )
