from __future__ import annotations

import pytest

pytestmark = pytest.mark.legacy_rag

from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = REPO_ROOT / "docker-compose.yml"


def test_rag_services_load_runtime_env_file_not_template():
    compose = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))

    for service_name in ("rag-api", "rag-worker"):
        env_file = compose["services"][service_name].get("env_file")
        env_files = env_file if isinstance(env_file, list) else [env_file]

        assert ".env" in env_files, f"config violation: {service_name} must load runtime .env"
        assert ".env.example" not in env_files, f"config violation: {service_name} must not use .env.example at runtime"
