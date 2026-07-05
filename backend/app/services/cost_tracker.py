import logging
from dataclasses import dataclass, field

from app.config import get_settings

logger = logging.getLogger(__name__)

# Pricing per 1M tokens (USD) — update when switching providers
_PRICING: dict[str, dict[str, float]] = {
    "ollama": {"input": 0.0, "output": 0.0},          # local, free
    "openai/gpt-4o": {"input": 5.0, "output": 15.0},
    "openai/gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "anthropic/claude-3-5-sonnet": {"input": 3.0, "output": 15.0},
}


@dataclass
class AgentCost:
    agent: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0


@dataclass
class RunCostSummary:
    run_id: str
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_cost_usd: float = 0.0
    by_agent: list[AgentCost] = field(default_factory=list)


def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Estimate cost in USD for a given model and token counts."""
    pricing = _PRICING.get(model) or _PRICING.get("ollama")
    input_cost = (prompt_tokens / 1_000_000) * pricing["input"]
    output_cost = (completion_tokens / 1_000_000) * pricing["output"]
    return round(input_cost + output_cost, 6)


def summarize_run_cost(run_id: str, token_usage: list) -> RunCostSummary:
    """Build a cost summary from the state's token_usage list."""
    cfg = get_settings()
    model_key = f"{cfg.llm.provider}/{cfg.llm.model}" if cfg.llm.provider != "ollama" else "ollama"

    summary = RunCostSummary(run_id=run_id)
    for usage in token_usage:
        cost = calculate_cost(model_key, usage.prompt_tokens, usage.completion_tokens)
        summary.by_agent.append(AgentCost(
            agent=usage.agent,
            model=model_key,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            cost_usd=cost,
        ))
        summary.total_prompt_tokens += usage.prompt_tokens
        summary.total_completion_tokens += usage.completion_tokens
        summary.total_cost_usd += cost

    if get_settings().cost_tracking.enabled:
        logger.info(
            "Run %s cost summary: $%.4f | %d prompt tokens | %d completion tokens",
            run_id,
            summary.total_cost_usd,
            summary.total_prompt_tokens,
            summary.total_completion_tokens,
        )

    return summary
