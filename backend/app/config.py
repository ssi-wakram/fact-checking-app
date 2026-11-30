from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _BACKEND_DIR.parent
# Prefer backend/.env; fall back to repo-root .env if only that exists.
if (_BACKEND_DIR / ".env").is_file():
    _ENV_FILE = _BACKEND_DIR / ".env"
elif (_REPO_ROOT / ".env").is_file():
    _ENV_FILE = _REPO_ROOT / ".env"
else:
    _ENV_FILE = _BACKEND_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Fact Checking App API"
    cors_origins: str = Field(default="http://localhost:3000", alias="CORS_ORIGINS")

    litellm_api_key: Optional[str] = Field(default=None, alias="LITELLM_API_KEY")
    litellm_base_url: Optional[str] = Field(default=None, alias="LITELLM_BASE_URL")
    litellm_model: Optional[str] = Field(default=None, alias="LITELLM_MODEL")
    # Optional — leave unset to use built-in local search (no Tavily account).
    tavily_api_key: Optional[str] = Field(default=None, alias="TAVILY_API_KEY")
    demo_mode: bool = Field(default=False, alias="DEMO_MODE")

    llm_timeout_sec: float = Field(default=60.0, alias="LLM_TIMEOUT_SEC")
    llm_max_retries: int = Field(default=2, alias="LLM_MAX_RETRIES")
    max_claims: int = Field(default=12, alias="MAX_CLAIMS", ge=1, le=50)

    research_concurrency: int = Field(default=4, alias="RESEARCH_CONCURRENCY", ge=1, le=20)
    max_queries_per_researcher: int = Field(
        default=3, alias="MAX_QUERIES_PER_RESEARCHER", ge=1, le=6
    )
    tavily_max_results: int = Field(default=5, alias="TAVILY_MAX_RESULTS", ge=1, le=10)
    tavily_search_depth: str = Field(default="basic", alias="TAVILY_SEARCH_DEPTH")
    tavily_timeout_sec: float = Field(default=30.0, alias="TAVILY_TIMEOUT_SEC")
    max_tavily_calls_per_request: int = Field(
        default=40, alias="MAX_TAVILY_CALLS_PER_REQUEST", ge=1, le=200
    )
    max_skeptic_queries_per_claim: int = Field(
        default=3, alias="MAX_SKEPTIC_QUERIES_PER_CLAIM", ge=1, le=6
    )
    skeptic_concurrency: int = Field(default=4, alias="SKEPTIC_CONCURRENCY", ge=1, le=20)
    max_verifier_research_rounds: int = Field(
        default=2, alias="MAX_VERIFIER_RESEARCH_ROUNDS", ge=0, le=5
    )
    run_timeout_sec: float = Field(default=600.0, alias="RUN_TIMEOUT_SEC", ge=30.0, le=3600.0)

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def litellm_ready(self) -> bool:
        return bool(
            self.litellm_api_key and self.litellm_base_url and self.litellm_model
        )

    @property
    def tavily_ready(self) -> bool:
        """Search is always available (local corpus, or Tavily when a key is set)."""
        return True

    @property
    def uses_tavily_api(self) -> bool:
        return bool(self.tavily_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
