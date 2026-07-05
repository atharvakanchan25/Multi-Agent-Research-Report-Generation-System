from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Annotated, Any
from uuid import uuid4

from pydantic import BaseModel, Field
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage


# ── Enums ────────────────────────────────────────────────────────────────────

class RunStatus(str, Enum):
    PENDING = "pending"
    PLANNING = "planning"
    RESEARCHING = "researching"
    VERIFYING = "verifying"
    WRITING = "writing"
    QA = "qa"
    AWAITING_REVIEW = "awaiting_review"
    REVISING = "revising"
    COMPLETE = "complete"
    FAILED = "failed"


class SubTaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETE = "complete"
    FAILED = "failed"


class ReviewDecision(str, Enum):
    APPROVED = "approved"
    REVISION_REQUESTED = "revision_requested"


# ── Sub-models ────────────────────────────────────────────────────────────────

class Citation(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4())[:8])
    url: str
    title: str
    snippet: str
    source_type: str = "web"
    credibility_score: float = 0.5


class SubTask(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4())[:8])
    question: str
    status: SubTaskStatus = SubTaskStatus.PENDING
    assigned_agent: str | None = None
    findings: str = ""
    citations: list[Citation] = Field(default_factory=list)
    confidence_score: float = 0.0
    iterations: int = 0
    error: str | None = None


class VerificationResult(BaseModel):
    verified_claims: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    low_confidence_claims: list[str] = Field(default_factory=list)
    overall_confidence: float = 0.0


class RevisionRequest(BaseModel):
    requested_at: datetime = Field(default_factory=datetime.utcnow)
    reviewer_notes: str
    sections_to_revise: list[str] = Field(default_factory=list)


class TokenUsage(BaseModel):
    agent: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated_cost_usd: float = 0.0


# ── Main Graph State ──────────────────────────────────────────────────────────

class ResearchState(BaseModel):
    # identity
    run_id: str = Field(default_factory=lambda: str(uuid4()))
    topic: str = ""
    status: RunStatus = RunStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # planning
    research_plan: list[str] = Field(default_factory=list)
    subtasks: list[SubTask] = Field(default_factory=list)

    # research outputs
    verification: VerificationResult = Field(default_factory=VerificationResult)

    # report
    report_draft: str = ""
    report_final: str = ""
    report_sections: dict[str, str] = Field(default_factory=dict)
    all_citations: list[Citation] = Field(default_factory=list)

    # qa
    qa_passed: bool = False
    qa_feedback: str = ""

    # human-in-the-loop
    review_decision: ReviewDecision | None = None
    revision_requests: list[RevisionRequest] = Field(default_factory=list)
    revision_count: int = 0

    # observability
    token_usage: list[TokenUsage] = Field(default_factory=list)
    agent_trace: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None

    # langgraph message channel (append-only)
    messages: Annotated[list[BaseMessage], add_messages] = Field(default_factory=list)

    model_config = {"arbitrary_types_allowed": True}

    def log_step(self, agent: str, action: str, detail: str = "") -> None:
        """Append a trace entry. NOTE: in LangGraph nodes, include the updated
        agent_trace in the returned dict rather than relying on this mutation."""
        self.agent_trace.append({
            "agent": agent,
            "action": action,
            "detail": detail,
            "timestamp": datetime.utcnow().isoformat(),
        })
        self.updated_at = datetime.utcnow()

    def get_subtask(self, task_id: str) -> SubTask | None:
        return next((t for t in self.subtasks if t.id == task_id), None)

    def all_subtasks_complete(self) -> bool:
        return all(t.status == SubTaskStatus.COMPLETE for t in self.subtasks)
