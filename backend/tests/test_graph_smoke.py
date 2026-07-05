"""
Smoke test: runs the full graph end-to-end with stub LLM responses.
No external services required (Ollama, Redis, Postgres all mocked).
Run with: pytest tests/test_graph_smoke.py -v
"""
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage

from app.graph.graph import build_graph
from app.graph.state import ResearchState, RunStatus, SubTaskStatus


def _mock_llm_response(content: str):
    """Returns a mock LLM that always responds with the given content."""
    mock = MagicMock()
    mock.ainvoke = AsyncMock(return_value=AIMessage(content=content))
    return mock


PLAN_RESPONSE = json.dumps([
    "What is the background of quantum computing?",
    "How does quantum computing threaten current encryption?",
    "What post-quantum solutions exist?",
])

VERIFICATION_RESPONSE = json.dumps({
    "verified_claims": ["Quantum computers can break RSA encryption"],
    "contradictions": [],
    "low_confidence_claims": [],
    "overall_confidence": 0.8,
})

QA_RESPONSE = json.dumps({
    "passed": True,
    "score": 0.85,
    "feedback": "Report is comprehensive and well-cited.",
    "missing_topics": [],
    "citation_issues": [],
})


@pytest.mark.asyncio
async def test_graph_runs_end_to_end():
    """Full graph smoke test: supervisor → researcher → critic → writer → qa → human_review."""

    with (
        patch("app.agents.supervisor.get_llm_for_agent",
              return_value=_mock_llm_response(PLAN_RESPONSE)),
        patch("app.agents.researcher.get_llm_for_agent",
              return_value=_mock_llm_response("Quantum computing uses qubits. [1]")),
        patch("app.agents.researcher.web_search", return_value=[]),
        patch("app.agents.researcher.vector_search", return_value=[]),
        patch("app.agents.researcher.ingest_search_results", new_callable=AsyncMock),
        patch("app.agents.critic.get_llm_for_agent",
              return_value=_mock_llm_response(VERIFICATION_RESPONSE)),
        patch("app.agents.writer.get_llm_for_agent",
              return_value=_mock_llm_response("# Report\n## Executive Summary\nTest report.")),
        patch("app.agents.qa.get_llm_for_agent",
              return_value=_mock_llm_response(QA_RESPONSE)),
    ):
        graph = build_graph(checkpointer=None)
        initial_state = ResearchState(
            topic="Impact of quantum computing on current encryption standards"
        )

        from langgraph.checkpoint.memory import MemorySaver
        graph = build_graph(checkpointer=MemorySaver())

        config = {"configurable": {"thread_id": initial_state.run_id}}

        # run until the interrupt (human review checkpoint)
        events = []
        async for event in graph.astream(
            {"run_id": initial_state.run_id, "topic": initial_state.topic},
            config=config,
        ):
            events.append(event)

        # graph should pause at human_review interrupt
        state_snapshot = await graph.aget_state(config)
        assert state_snapshot is not None

        # verify the pipeline ran all expected nodes
        node_names = [list(e.keys())[0] for e in events if e]
        assert "supervisor" in node_names
        assert "researcher" in node_names
        assert "critic" in node_names
        assert "writer" in node_names
        assert "qa" in node_names


@pytest.mark.asyncio
async def test_supervisor_fallback_on_bad_llm_response():
    """Supervisor should use fallback decomposition if LLM returns invalid JSON."""
    with patch("app.agents.supervisor.get_llm_for_agent",
               return_value=_mock_llm_response("not valid json at all")):
        from app.agents.supervisor import supervisor_node
        state = ResearchState(topic="Test topic")
        result = await supervisor_node(state)
        assert len(result["subtasks"]) >= 1
        assert result["status"] == RunStatus.RESEARCHING


@pytest.mark.asyncio
async def test_state_schema_serialization():
    """State must be fully serializable (required for Redis checkpointing)."""
    state = ResearchState(topic="Test")
    dumped = state.model_dump()
    restored = ResearchState(**dumped)
    assert restored.topic == state.topic
    assert restored.run_id == state.run_id
