import logging

from langgraph.types import interrupt

from app.graph.state import ResearchState, ReviewDecision, RunStatus

logger = logging.getLogger(__name__)


async def human_review_node(state: ResearchState) -> dict:
    """
    Pauses the graph and waits for a human decision via LangGraph interrupt.
    The graph resumes when POST /runs/{id}/review is called with a decision.
    """
    state.log_step("human_review", "awaiting_decision")

    # LangGraph interrupt — suspends execution here, persists state to checkpointer.
    # The value passed to interrupt() is surfaced to the caller via the run's state.
    # When resumed via aupdate_state, the interrupt() call returns the injected value.
    interrupt({
        "run_id": state.run_id,
        "report_draft": state.report_draft,
        "qa_feedback": state.qa_feedback,
        "prompt": "Please review the report draft. Approve, or request revisions.",
    })

    # Execution resumes here after the human submits their decision via /review endpoint.
    # The review_decision field is injected directly into state by submit_review().
    decision = state.review_decision or ReviewDecision.APPROVED
    notes = state.revision_requests[-1].reviewer_notes if state.revision_requests else ""

    state.log_step("human_review", "decision_received", f"decision={decision}")

    if decision == ReviewDecision.REVISION_REQUESTED:
        from app.graph.state import RevisionRequest
        revision = RevisionRequest(
            reviewer_notes=notes,
            sections_to_revise=[],
        )
        return {
            "review_decision": ReviewDecision.REVISION_REQUESTED,
            "revision_requests": state.revision_requests + [revision],
            "revision_count": state.revision_count + 1,
            "status": RunStatus.REVISING,
            "agent_trace": state.agent_trace,
        }

    return {
        "review_decision": ReviewDecision.APPROVED,
        "report_final": state.report_draft,
        "status": RunStatus.COMPLETE,
        "agent_trace": state.agent_trace,
    }
