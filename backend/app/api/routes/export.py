import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.db.models import ReportModel, RunModel
from app.db.session import get_db
from app.graph.state import RunStatus
from app.tools.export import ExportPayload, export_docx, export_pdf

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/runs", tags=["export"])

_MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


@router.get("/{run_id}/export/{fmt}")
async def export_report(
    run_id: str,
    fmt: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Export the finalized report as PDF or DOCX.
    Only available once the run status is 'complete'.

    GET /runs/{run_id}/export/pdf
    GET /runs/{run_id}/export/docx
    """
    if fmt not in _MIME:
        raise HTTPException(status_code=400, detail=f"Unsupported format {fmt!r}. Use 'pdf' or 'docx'.")

    result = await db.execute(
        select(RunModel)
        .where(RunModel.id == run_id)
        .options(
            selectinload(RunModel.report).selectinload(ReportModel.citations)
        )
    )
    run = result.scalar_one_or_none()

    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id!r} not found.")

    if run.status != RunStatus.COMPLETE:
        raise HTTPException(
            status_code=409,
            detail=f"Run is in status {run.status!r}. Export is only available after the run completes.",
        )

    if run.report is None:
        raise HTTPException(status_code=404, detail="No report found for this run.")

    cfg = get_settings()
    report = run.report

    # build the verification data from the state snapshot if available
    snapshot = run.state_snapshot or {}
    verification = snapshot.get("verification", {})

    payload = ExportPayload(
        run_id=run.id,
        topic=run.topic,
        report_text=report.final or report.draft,
        citations=[
            {
                "id": c.id,
                "url": c.url,
                "title": c.title,
                "snippet": c.snippet,
                "source_type": c.source_type,
                "credibility_score": c.credibility_score,
            }
            for c in report.citations
        ],
        contradictions=verification.get("contradictions", []),
        low_confidence_claims=verification.get("low_confidence_claims", []),
        overall_confidence=verification.get("overall_confidence", 0.0),
        created_at=report.created_at or datetime.utcnow(),
        total_prompt_tokens=run.total_prompt_tokens,
        total_completion_tokens=run.total_completion_tokens,
        total_cost_usd=run.total_cost_usd,
        model=f"{cfg.llm.provider}/{cfg.llm.model}",
    )

    if fmt == "pdf":
        file_bytes = await export_pdf(payload)
    else:
        file_bytes = await export_docx(payload)

    safe_topic = run.topic[:40].replace(" ", "_").replace("/", "-")
    filename = f"report_{safe_topic}_{run_id[:8]}.{fmt}"

    logger.info("Exported run %s as %s (%d bytes)", run_id, fmt, len(file_bytes))

    return Response(
        content=file_bytes,
        media_type=_MIME[fmt],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
