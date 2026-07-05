from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings


class LLMConfig(BaseSettings):
    provider: Literal["ollama", "openai", "anthropic"] = "ollama"
    model: str = "llama3.2:3b"
    temperature: float = 0.3
    max_tokens: int = 4096
    base_url: str = "http://ollama:11434"


class EmbeddingsConfig(BaseSettings):
    provider: str = "sentence-transformers"
    model: str = "all-MiniLM-L6-v2"


class SearchConfig(BaseSettings):
    primary: Literal["tavily", "duckduckgo"] = "duckduckgo"
    fallback: str = "duckduckgo"
    max_results: int = 5


class VectorStoreConfig(BaseSettings):
    provider: str = "chromadb"
    host: str = "chromadb"
    port: int = 8000
    collection: str = "research_docs"


class AgentsConfig(BaseSettings):
    max_research_agents: int = 3
    max_iterations: int = 5
    retry_attempts: int = 3
    retry_backoff_seconds: int = 2


class GuardrailsConfig(BaseSettings):
    max_input_length: int = 2000
    enable_pii_scrub: bool = True
    enable_content_moderation: bool = True


class CostTrackingConfig(BaseSettings):
    enabled: bool = True
    log_per_agent: bool = True


class Settings(BaseSettings):
    # service
    app_name: str = "Multi-Agent Research System"
    debug: bool = False
    api_key: str = Field(default="dev-secret", alias="API_KEY")

    # databases
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@postgres:5432/research",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")

    # optional external keys
    tavily_api_key: str = Field(default="", alias="TAVILY_API_KEY")
    langfuse_public_key: str = Field(default="", alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str = Field(default="", alias="LANGFUSE_SECRET_KEY")
    langfuse_host: str = Field(default="http://langfuse:3000", alias="LANGFUSE_HOST")

    # nested configs (populated from YAML, overridable via env)
    llm: LLMConfig = LLMConfig()
    embeddings: EmbeddingsConfig = EmbeddingsConfig()
    search: SearchConfig = SearchConfig()
    vector_store: VectorStoreConfig = VectorStoreConfig()
    agents: AgentsConfig = AgentsConfig()
    guardrails: GuardrailsConfig = GuardrailsConfig()
    cost_tracking: CostTrackingConfig = CostTrackingConfig()

    model_config = {"env_file": ".env", "populate_by_name": True}


def _load_yaml() -> dict:
    # Allow LOCAL_CONFIG=local to use config/local.yaml for local dev
    import os
    config_name = os.environ.get("LOCAL_CONFIG", "default")
    yaml_path = Path(__file__).parent.parent.parent / "config" / f"{config_name}.yaml"
    if not yaml_path.exists():
        yaml_path = Path(__file__).parent.parent.parent / "config" / "default.yaml"
    if yaml_path.exists():
        return yaml.safe_load(yaml_path.read_text()) or {}
    return {}


@lru_cache
def get_settings() -> Settings:
    raw = _load_yaml()
    return Settings(
        llm=LLMConfig(**raw.get("llm", {})),
        embeddings=EmbeddingsConfig(**raw.get("embeddings", {})),
        search=SearchConfig(**raw.get("search", {})),
        vector_store=VectorStoreConfig(**raw.get("vector_store", {})),
        agents=AgentsConfig(**raw.get("agents", {})),
        guardrails=GuardrailsConfig(**raw.get("guardrails", {})),
        cost_tracking=CostTrackingConfig(**raw.get("cost_tracking", {})),
    )
