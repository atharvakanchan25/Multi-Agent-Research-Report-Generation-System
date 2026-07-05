import logging

from langchain_core.messages import HumanMessage, SystemMessage

from app.graph.state import ResearchState, RunStatus
from app.services.llm import get_llm_for_agent

logger = logging.getLogger(__name__)

_SYSTEM = """You are a professional research writer. Using the verified research findings,
write a comprehensive, well-structured report. The report MUST include:

1. **Executive Summary** (2-3 sentences)
2. **Introduction** (context and scope)
3. **Findings** (one section per sub-question, with inline citations [1], [2], etc.)
4. **Analysis** (synthesize findings, identify patterns and implications)
5. **Conclusion** (key takeaways)
6. **References** (numbered list matching inline citations)

Write in a professional, neutral tone. Be thorough but concise. Use markdown formatting."""


async def writer_node(state: ResearchState) -> dict:
    """Synthesizes all verified findings into a structured report draft."""
    state.log_step("writer", "writing_start")

    context = _build_context(state)
    llm = get_llm_for_agent("writer", temperature=0.4)

    try:
        response = await llm.ainvoke([
            SystemMessage(content=_SYSTEM),
            HumanMessage(content=context),
        ])
        draft = response.content
    except Exception as exc:
        logger.error("Writer LLM failed: %s", exc)
        draft = _stub_report(state)

    sections = _parse_sections(draft)
    state.log_step("writer", "draft_complete", f"{len(draft)} chars")

    return {
        "report_draft": draft,
        "report_sections": sections,
        "status": RunStatus.QA,
        "agent_trace": state.agent_trace,
    }


def _build_context(state: ResearchState) -> str:
    lines = [
        f"# Research Topic\n{state.topic}\n",
        f"## Verification Summary",
        f"Overall confidence: {state.verification.overall_confidence:.0%}",
        f"Contradictions found: {len(state.verification.contradictions)}",
        "",
        "## Research Findings",
    ]
    for i, task in enumerate(state.subtasks, 1):
        lines.append(f"\n### Sub-question {i}: {task.question}")
        lines.append(task.findings or "[no findings available]")

    if state.verification.contradictions:
        lines.append("\n## Known Contradictions (address in report)")
        lines.extend(f"- {c}" for c in state.verification.contradictions)

    lines.append("\n## Sources")
    for i, citation in enumerate(state.all_citations, 1):
        lines.append(f"[{i}] {citation.title} — {citation.url}")

    return "\n".join(lines)


def _parse_sections(report: str) -> dict[str, str]:
    """Extract named sections from the markdown report."""
    import re
    sections: dict[str, str] = {}
    pattern = re.compile(r"^#{1,3}\s+(.+)$", re.MULTILINE)
    matches = list(pattern.finditer(report))
    for i, match in enumerate(matches):
        title = match.group(1).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(report)
        sections[title] = report[start:end].strip()
    return sections


def _stub_report(state: ResearchState) -> str:
    return f"""# Research Report: {state.topic}

## Executive Summary
[STUB] This report covers {state.topic}. Full content pending LLM availability.

## Findings
{chr(10).join(f'- {t.question}: {t.findings[:200] if t.findings else "[pending]"}' for t in state.subtasks)}

## Conclusion
[STUB] Conclusion pending.
"""
