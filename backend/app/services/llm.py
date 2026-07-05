from functools import lru_cache
from typing import Any

from langchain_core.language_models import BaseChatModel

from app.config import get_settings


def _build_ollama(cfg) -> BaseChatModel:
    from langchain_ollama import ChatOllama
    return ChatOllama(
        model=cfg.model,
        temperature=cfg.temperature,
        base_url=cfg.base_url,
        num_predict=cfg.max_tokens,
    )


def _build_openai(cfg) -> BaseChatModel:
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=cfg.model, temperature=cfg.temperature, max_tokens=cfg.max_tokens)


def _build_anthropic(cfg) -> BaseChatModel:
    from langchain_anthropic import ChatAnthropic
    return ChatAnthropic(model=cfg.model, temperature=cfg.temperature, max_tokens=cfg.max_tokens)


_BUILDERS = {
    "ollama": _build_ollama,
    "openai": _build_openai,
    "anthropic": _build_anthropic,
}


@lru_cache
def get_llm() -> BaseChatModel:
    cfg = get_settings().llm
    builder = _BUILDERS.get(cfg.provider)
    if not builder:
        raise ValueError(f"Unknown LLM provider: {cfg.provider}")
    return builder(cfg)


def get_llm_for_agent(agent_name: str, **overrides: Any) -> BaseChatModel:
    """Return a (possibly overridden) LLM instance for a specific agent."""
    cfg = get_settings().llm
    builder = _BUILDERS[cfg.provider]
    if not overrides:
        return get_llm()
    # rebuild with overrides (e.g. temperature=0 for critic)
    from copy import deepcopy
    patched = deepcopy(cfg)
    for k, v in overrides.items():
        setattr(patched, k, v)
    return builder(patched)
