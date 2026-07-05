from datetime import datetime

from pydantic import BaseModel, Field

from app.graph.state import ReviewDecision, RunStatus


class CreateRunRequest(BaseModel):
    topic: str = Field(..., min_length=10, max_length=2000,
                       description="The research topic or question to investigate.")


class CreateRunResponse(BaseModel):
    run_id: str
    topic: str
    status: RunStatus
    created_at: datetime


class RunStatusResponse(BaseModel):
    run_id: str
    topic: str
    status: RunStatus
    created_at: datetime
    updated_at: datetime
    error: str | None
    total_prompt_tokens: int
    total_completion_tokens: int
    total_cost_usd: float
    report: "ReportResponse | None" = None


class ReportResponse(BaseModel):
    draft: str
    final: str
    sections: dict[str, str]
    qa_feedback: str
    revision_count: int
    review_decision: str | None
    citations: list["CitationResponse"] = []


class CitationResponse(BaseModel):
    id: str
    url: str
    title: str
    snippet: str
    source_type: str
    credibility_score: float


class ReviewRequest(BaseModel):
    decision: ReviewDecision
    notes: str = ""
    sections_to_revise: list[str] = Field(default_factory=list)


class ReviewResponse(BaseModel):
    run_id: str
    decision: ReviewDecision
    message: str
