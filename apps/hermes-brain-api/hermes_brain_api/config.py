from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="HERMES_BRAIN_API_", env_file=".env", extra="ignore")

    app_name: str = "hermes-brain-api"
    app_version: str = "0.1.0"
    environment: Literal["development", "staging", "production"] = Field(default="development", alias="HERMES_BRAIN_ENV")
    host: str = "0.0.0.0"
    port: int = 9715
    hermes_brain_path: Path = Field(default_factory=lambda: _REPO_ROOT / "hermes-brain", alias="HERMES_BRAIN_PATH")
    secret_scan_enabled: bool = Field(default=True, alias="HERMES_BRAIN_SECRET_SCAN_ENABLED")
    database_url: str | None = Field(default=None, alias="DATABASE_URL")
    init_db_on_startup: bool = Field(default=True, alias="HERMES_BRAIN_INIT_DB_ON_STARTUP")
    write_lint_report: bool = Field(default=True, alias="HERMES_BRAIN_WRITE_LINT_REPORT")
    api_key: str = Field(default="change-me", alias="HERMES_BRAIN_API_KEY")
    admin_token: str = Field(default="change-me-admin", alias="HERMES_BRAIN_ADMIN_TOKEN")

    def validate_runtime_secrets(self) -> None:
        if self.environment == "development":
            return

        insecure_values = []
        if self.api_key == "change-me":
            insecure_values.append("HERMES_BRAIN_API_KEY")
        if self.admin_token == "change-me-admin":
            insecure_values.append("HERMES_BRAIN_ADMIN_TOKEN")

        if insecure_values:
            variables = ", ".join(insecure_values)
            raise RuntimeError(
                f"Refusing to start Hermes Brain API in {self.environment!r}: "
                f"replace placeholder secret value(s) for {variables}. "
                "Generate unique secrets for each environment and set them before startup."
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
