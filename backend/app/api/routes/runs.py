import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.schemas import CreateRunRequest, CreateRunResponse, RunStatusResponse, ReportResponse, CitationResponse
from app.db.models import RunModel, ReportModel
from app.db.session import get_db
from app.services.guardrails import validate_and_sanitize
from app.services.run_manager import create_run, execute_run

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/runs", tags=["runs"])


@router.post("", response_model=CreateRunResponse, status_code=202)
async def start_run(
    body: CreateRunRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Validate the topic, create a run record, and kick off the research graph
    as a background task. Returns immediately with the run_id for polling/streaming.
    """
    validation = validate_and_sanitize(body.topic)
    if not validation.valid:
        raise HTTPException(status_code=422, detail=validation.error)

    run = await create_run(topic=validation.sanitized_input, db=db)
    await db.commit()
    background_tasks.add_task(execute_run, run_id=run.id, topic=run.topic)

    logger.info("Started run %s for topic: %r", run.id, run.topic)
    return CreateRunResponse(
        run_id=run.id,
        topic=run.topic,
        status=run.status,
        created_at=run.created_at,
    )


@router.get("/{run_id}", response_model=RunStatusResponse)
async def get_run(run_id: str, db: AsyncSession = Depends(get_db)):
    """Return the current status and results of a run."""
    result = await db.execute(
        select(RunModel)
        .where(RunModel.id == run_id)
        .options(selectinload(RunModel.report).selectinload(ReportModel.citations))
    )
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id!r} not found.")

    report_resp = None
    if run.report:
        report_resp = ReportResponse(
            draft=run.report.draft,
            final=run.report.final,
            sections=run.report.sections or {},
            qa_feedback=run.report.qa_feedback,
            revision_count=run.report.revision_count,
            review_decision=run.report.review_decision,
            citations=[
                CitationResponse(
                    id=c.id, url=c.url, title=c.title,
                    snippet=c.snippet, source_type=c.source_type,
                    credibility_score=c.credibility_score,
                )
                for c in run.report.citations
            ],
        )

    return RunStatusResponse(
        run_id=run.id,
        topic=run.topic,
        status=run.status,
        created_at=run.created_at,
        updated_at=run.updated_at,
        error=run.error,
        total_prompt_tokens=run.total_prompt_tokens,
        total_completion_tokens=run.total_completion_tokens,
        total_cost_usd=run.total_cost_usd,
        report=report_resp,
    )
