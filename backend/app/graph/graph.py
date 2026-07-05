import logging
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents.critic import critic_node
from app.agents.human_review import human_review_node
from app.agents.qa import qa_node
from app.agents.researcher import researcher_node
from app.agents.supervisor import supervisor_node
from app.agents.writer import writer_node
from app.graph.state import ResearchState, ReviewDecision, RunStatus

logger = logging.getLogger(__name__)

SUPERVISOR = "supervisor"
RESEARCHER = "researcher"
CRITIC = "critic"
WRITER = "writer"
QA = "qa"
HUMAN_REVIEW = "human_review"


def route_after_qa(state: ResearchState) -> str:
    if not state.qa_passed and state.revision_count < _max_revisions():
        logger.info("QA failed (revision %d), routing back to writer", state.revision_count)
        return WRITER
    return HUMAN_REVIEW


def route_after_human_review(state: ResearchState) -> str:
    if state.review_decision == ReviewDecision.REVISION_REQUESTED:
        logger.info("Human requested revision %d", state.revision_count)
        return WRITER
    return END


def route_after_supervisor(state: ResearchState) -> str:
    if not state.subtasks:
        logger.error("Supervisor produced no subtasks — ending run")
        return END
    return RESEARCHER


def build_graph(checkpointer=None) -> Any:
    graph = StateGraph(ResearchState)

    graph.add_node(SUPERVISOR, supervisor_node)
    graph.add_node(RESEARCHER, researcher_node)
    graph.add_node(CRITIC, critic_node)
    graph.add_node(WRITER, writer_node)
    graph.add_node(QA, qa_node)
    graph.add_node(HUMAN_REVIEW, human_review_node)

    graph.add_edge(START, SUPERVISOR)
    graph.add_conditional_edges(SUPERVISOR, route_after_supervisor, {
        RESEARCHER: RESEARCHER,
        END: END,
    })
    graph.add_edge(RESEARCHER, CRITIC)
    graph.add_edge(CRITIC, WRITER)
    graph.add_edge(WRITER, QA)
    graph.add_conditional_edges(QA, route_after_qa, {
        WRITER: WRITER,
        HUMAN_REVIEW: HUMAN_REVIEW,
    })
    graph.add_conditional_edges(HUMAN_REVIEW, route_after_human_review, {
        WRITER: WRITER,
        END: END,
    })

    return graph.compile(
        checkpointer=checkpointer,
        interrupt_before=[HUMAN_REVIEW],
    )


def _max_revisions() -> int:
    from app.config import get_settings
    return get_settings().agents.max_iterations
