import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import ReviewRequest, ReviewResponse
from app.db.models import RunModel
from app.db.session import get_db
from app.graph.state import RunStatus
from app.services.run_manager import submit_review

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/runs", tags=["review"])


async def _run_submit_review(run_id, decision, notes, sections):
    """Run submit_review with its own DB session (background task)."""
    from app.db.session import _get_session_factory
    session_factory = _get_session_factory()
    async with session_factory() as db:
        await submit_review(
            run_id=run_id,
            decision=decision,
            notes=notes,
            sections=sections,
            db=db,
        )


@router.post("/{run_id}/review", response_model=ReviewResponse)
async def submit_human_review(
    run_id: str,
    body: ReviewRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(RunModel).where(RunModel.id == run_id))
    run = result.scalar_one_or_none()

    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id!r} not found.")

    if run.status != RunStatus.AWAITING_REVIEW:
        raise HTTPException(
            status_code=409,
            detail=f"Run is in status {run.status!r}, not awaiting_review.",
        )

    background_tasks.add_task(
        _run_submit_review,
        run_id,
        body.decision,
        body.notes,
        body.sections_to_revise,
    )

    logger.info("Review submitted for run %s: %s", run_id, body.decision)
    return ReviewResponse(
        run_id=run_id,
        decision=body.decision,
        message=(
            "Report approved. Finalizing export."
            if body.decision.value == "approved"
            else "Revision requested. Re-entering writer agent."
        ),
    )
