import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings
from app.graph.state import ResearchState, RunStatus, SubTask, SubTaskStatus

logger = logging.getLogger(__name__)

_SYSTEM = """You are a research supervisor. Given a research topic, decompose it into
3-5 focused sub-questions that together fully cover the topic. Each sub-question should
be independently researchable. Return ONLY a JSON array of strings, no other text.
Example: ["What is X?", "How does Y affect Z?", "What are the implications of W?"]"""


async def supervisor_node(state: ResearchState) -> dict:
    """Decomposes the research topic into a plan of subtasks."""
    from app.services.llm import get_llm_for_agent

    state.log_step("supervisor", "planning", f"topic={state.topic!r}")

    llm = get_llm_for_agent("supervisor", temperature=0.2)
    cap = get_settings().agents.max_research_agents

    try:
        response = await llm.ainvoke([
            SystemMessage(content=_SYSTEM),
            HumanMessage(content=f"Research topic: {state.topic}"),
        ])
        # Strip markdown code fences if present
        content = response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        questions: list[str] = json.loads(content.strip())
        if not isinstance(questions, list):
            raise ValueError("LLM did not return a list")
    except Exception as exc:
        logger.warning("Supervisor LLM failed, using fallback decomposition: %s", exc)
        questions = _fallback_decompose(state.topic)

    subtasks = [SubTask(question=q) for q in questions[:cap]]
    state.log_step("supervisor", "plan_created", f"{len(subtasks)} subtasks")

    return {
        "research_plan": questions,
        "subtasks": subtasks,
        "status": RunStatus.RESEARCHING,
        "agent_trace": state.agent_trace,
    }


def _fallback_decompose(topic: str) -> list[str]:
    return [
        f"What is the background and context of: {topic}?",
        f"What are the current developments related to: {topic}?",
        f"What are the key challenges and implications of: {topic}?",
    ]
