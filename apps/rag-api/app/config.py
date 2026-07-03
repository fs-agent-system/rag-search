from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "hermes-rag-api"
    app_version: str = "0.1.0"
    api_key: str = "change-me"
    qdrant_url: str = "http://qdrant:6333"
    redis_url: str = "redis://redis:6379/0"
    qdrant_collection: str = "hermes_rag_chunks"
    role_policy_path: str = "/config/role-policy.yml"
    source_policy_path: str = "/config/source-policy.yml"
    glossary_path: str = "/config/glossary.vi-en.yml"
    chunking_policy_path: str = "/config/chunking-policy.yml"
    workspace_path: str = "/workspace"

    model_config = SettingsConfigDict(env_file=".env", env_prefix="RAG_")


settings = Settings()
