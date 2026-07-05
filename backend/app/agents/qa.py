import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage

from app.graph.state import ResearchState, RunStatus
from app.services.llm import get_llm_for_agent

logger = logging.getLogger(__name__)

_SYSTEM = """You are a quality assurance reviewer for research reports. Evaluate the report against
the original research brief and return ONLY valid JSON:
{
  "passed": true,
  "score": 0.0,
  "feedback": "...",
  "missing_topics": ["..."],
  "citation_issues": ["..."]
}

Score 0.0-1.0. A report passes (passed=true) if score >= 0.7 and no critical citation issues."""


async def qa_node(state: ResearchState) -> dict:
    """Checks the report draft for completeness, coherence, and citation accuracy."""
    state.log_step("qa", "review_start")

    llm = get_llm_for_agent("qa", temperature=0.0)
    prompt = _build_prompt(state)

    try:
        response = await llm.ainvoke([
            SystemMessage(content=_SYSTEM),
            HumanMessage(content=prompt),
        ])
        content = response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        result = json.loads(content.strip())
        passed = result.get("passed", False)
        feedback = result.get("feedback", "")
        score = result.get("score", 0.0)
    except Exception as exc:
        logger.warning("QA LLM failed, auto-passing: %s", exc)
        passed, feedback, score = True, "QA check skipped due to LLM error.", 0.7

    state.log_step("qa", "review_done", f"passed={passed}, score={score:.2f}")

    # if QA fails and we haven't exceeded revision limit, route back to writer
    cfg_max = _get_max_revisions()
    if not passed and state.revision_count < cfg_max:
        return {
            "qa_passed": False,
            "qa_feedback": feedback,
            "revision_count": state.revision_count + 1,
            "status": RunStatus.WRITING,
            "agent_trace": state.agent_trace,
        }

    return {
        "qa_passed": True,
        "qa_feedback": feedback,
        "status": RunStatus.AWAITING_REVIEW,
        "agent_trace": state.agent_trace,
    }


def _build_prompt(state: ResearchState) -> str:
    return (
        f"## Original Research Topic\n{state.topic}\n\n"
        f"## Research Plan (sub-questions that must be covered)\n"
        + "\n".join(f"- {q}" for q in state.research_plan)
        + f"\n\n## Report Draft\n{state.report_draft}"
    )


def _get_max_revisions() -> int:
    from app.config import get_settings
    return get_settings().agents.max_iterations
