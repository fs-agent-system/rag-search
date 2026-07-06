from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_REPO_ROOT = Path(__file__).resolve().parents[3]


_CONFIG_GROUP_BY_NAME = {
    "agent-profiles.yml": "shared",
    "role-policy.yml": "shared",
    "glossary.vi-en.yml": "shared",
    "source-policy.yml": "legacy-rag",
    "chunking-policy.yml": "legacy-rag",
}


def _default_config_path(name: str) -> str:
    group = _CONFIG_GROUP_BY_NAME.get(name)
    candidates = []
    if group:
        candidates.extend([Path("/config") / group / name, _REPO_ROOT / "config" / group / name])
    candidates.extend([Path("/config") / name, _REPO_ROOT / "config" / name])
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return str(candidates[0])


class Settings(BaseSettings):
    app_name: str = "hermes-rag-api"
    app_version: str = "0.1.0"
    api_key: str = Field(default="change-me", repr=False)
    admin_token: str = Field(default="change-me-admin", repr=False)
    rate_limit_per_minute: int = 60
    qdrant_url: str = "http://qdrant:6333"
    redis_url: str = Field(default="redis://redis:6379/0", repr=False)
    qdrant_collection: str = "hermes_rag_chunks"
    role_policy_path: str = Field(default_factory=lambda: _default_config_path("role-policy.yml"))
    source_policy_path: str = Field(default_factory=lambda: _default_config_path("source-policy.yml"))
    glossary_path: str = Field(default_factory=lambda: _default_config_path("glossary.vi-en.yml"))
    chunking_policy_path: str = Field(default_factory=lambda: _default_config_path("chunking-policy.yml"))
    workspace_path: str = "/workspace"
    request_timeout_seconds: float = 2.0

    model_config = SettingsConfigDict(env_file=".env", env_prefix="RAG_", extra="ignore")

    @field_validator("api_key")
    @classmethod
    def non_empty_api_key(cls, value: str) -> str:
        if not value:
            raise ValueError("RAG_API_KEY must not be empty")
        return value

    @field_validator("admin_token")
    @classmethod
    def non_empty_admin_token(cls, value: str) -> str:
        if not value:
            raise ValueError("RAG_ADMIN_TOKEN must not be empty")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
