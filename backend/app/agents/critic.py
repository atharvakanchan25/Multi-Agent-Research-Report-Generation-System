import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage

from app.graph.state import ResearchState, RunStatus, VerificationResult
from app.services.llm import get_llm_for_agent

logger = logging.getLogger(__name__)

_SYSTEM = """You are a fact-verification specialist. Review the research findings below and:
1. List verified, well-supported claims
2. List any contradictions between sources
3. List claims with low confidence or insufficient sourcing
4. Give an overall confidence score from 0.0 to 1.0

Return ONLY valid JSON matching this schema:
{
  "verified_claims": ["..."],
  "contradictions": ["..."],
  "low_confidence_claims": ["..."],
  "overall_confidence": 0.0
}"""


async def critic_node(state: ResearchState) -> dict:
    """Cross-references all subtask findings and scores overall confidence."""
    state.log_step("critic", "verification_start", f"{len(state.subtasks)} subtasks")

    findings_text = _format_findings(state)
    llm = get_llm_for_agent("critic", temperature=0.0)  # deterministic for fact-checking

    try:
        response = await llm.ainvoke([
            SystemMessage(content=_SYSTEM),
            HumanMessage(content=findings_text),
        ])
        content = response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        data = json.loads(content.strip())
        verification = VerificationResult(**data)
    except Exception as exc:
        logger.warning("Critic LLM failed, using stub verification: %s", exc)
        verification = _stub_verification(state)

    # propagate confidence scores back to subtasks
    updated_subtasks = [
        t.model_copy(update={"confidence_score": verification.overall_confidence})
        for t in state.subtasks
    ]

    state.log_step("critic", "verification_done",
                   f"confidence={verification.overall_confidence:.2f}, "
                   f"contradictions={len(verification.contradictions)}")

    return {
        "verification": verification,
        "subtasks": updated_subtasks,
        "status": RunStatus.WRITING,
        "agent_trace": state.agent_trace,
    }


def _format_findings(state: ResearchState) -> str:
    lines = [f"Research Topic: {state.topic}\n"]
    for i, task in enumerate(state.subtasks, 1):
        lines.append(f"--- Sub-question {i}: {task.question} ---")
        lines.append(task.findings or "[no findings]")
        lines.append("")
    return "\n".join(lines)


def _stub_verification(state: ResearchState) -> VerificationResult:
    return VerificationResult(
        verified_claims=["[STUB] All claims pending real verification"],
        contradictions=[],
        low_confidence_claims=[],
        overall_confidence=0.5,
    )
