from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.legacy_rag]


def _require_integration():
    if os.getenv("RUN_RAG_INTEGRATION") != "1":
        pytest.skip("Set RUN_RAG_INTEGRATION=1 after starting Docker Compose services for integration tests")


def test_docker_compose_index_and_role_search_contract(tmp_path, monkeypatch):
    _require_integration()
    from qdrant_client import QdrantClient
    from qdrant_client.http import models as qm
    from redis import Redis

    from rag_api.role_policy import assert_role_allowed
    from rag_api.retriever import QdrantRetriever
    from rag_worker import indexing_job

    qdrant_url = os.getenv("RAG_QDRANT_URL", "http://localhost:6333")
    redis_url = os.getenv("RAG_REDIS_URL", "redis://localhost:6379/0")
    collection = os.getenv("RAG_QDRANT_COLLECTION", "hermes_rag_chunks")
    project_id = "pytest-rag-integration"
    workspace_id = "sample-workspace"

    workspace = tmp_path / "workspace"
    (workspace / "docs" / "architecture").mkdir(parents=True)
    (workspace / "docs" / "deployment").mkdir(parents=True)
    (workspace / "docs" / "api").mkdir(parents=True)
    (workspace / "docs" / "client").mkdir(parents=True)
    (workspace / "docs" / "design").mkdir(parents=True)
    (workspace / "src").mkdir()
    (workspace / "docs" / "architecture" / "rag.md").write_text("RAG architecture uses Qdrant vector search Redis cache FastAPI API deployment.", encoding="utf-8")
    (workspace / "docs" / "deployment" / "docker-compose.md").write_text("Docker Compose deployment runs qdrant redis rag-api rag-worker services.", encoding="utf-8")
    (workspace / "docs" / "api" / "search.md").write_text("API docs describe /v1/rag/search and context pack endpoints.", encoding="utf-8")
    (workspace / "docs" / "client" / "roadmap.md").write_text("Roadmap status release note delivery progress for account manager.", encoding="utf-8")
    (workspace / "docs" / "design" / "user-flow.md").write_text("User flow UI spec design screen navigation. Tài liệu giao diện cho người dùng.", encoding="utf-8")
    (workspace / "src" / "backend.py").write_text("class BackendInternal: pass # backend internals source code", encoding="utf-8")
    (workspace / ".env").write_text("API_KEY=must-not-index", encoding="utf-8")
    (workspace / "docs" / "client" / "leaked.md").write_text("TOKEN=must-not-index", encoding="utf-8")

    source_policy = tmp_path / "source-policy.yml"
    source_policy.write_text(
        """
rules:
  - match: {path_glob: "**/.env"}
    action: deny
    security_level: secret
  - match: {path_glob: "**/docs/architecture/**/*.md"}
    action: allow
    source_type: architecture
    security_level: internal
  - match: {path_glob: "**/docs/deployment/**/*.md"}
    action: allow
    source_type: deployment
    security_level: internal
  - match: {path_glob: "**/docs/api/**/*.md"}
    action: allow
    source_type: docs
    security_level: internal
  - match: {path_glob: "**/docs/client/**/*.md"}
    action: allow
    source_type: roadmap
    security_level: restricted
  - match: {path_glob: "**/docs/design/**/*.md"}
    action: allow
    source_type: design
    security_level: internal
  - match: {path_glob: "**/src/**/*.py"}
    action: allow
    source_type: source
    security_level: internal
""".strip(),
        encoding="utf-8",
    )

    redis = Redis.from_url(redis_url)
    qdrant = QdrantClient(url=qdrant_url)
    monkeypatch.setattr(indexing_job, "COLLECTION", collection)
    report = indexing_job.process_job(
        {"project_id": project_id, "workspace_id": workspace_id, "workspace_path": str(workspace), "source_policy_path": str(source_policy)},
        redis_client=redis,
        qdrant_client=qdrant,
    )
    assert report["status"] == "ok", f"source violation: indexing failed: {report}"
    assert report["files_skipped_secret"] == 1, f"security violation: secret pattern file was not skipped: {report}"

    points, _ = qdrant.scroll(collection_name=collection, scroll_filter=qm.Filter(must=[qm.FieldCondition(key="project_id", match=qm.MatchValue(value=project_id))]), limit=100, with_payload=True)
    paths = {point.payload["path"] for point in points}
    assert ".env" not in paths, "security violation: .env must not be indexed"
    assert "docs/client/leaked.md" not in paths, "security violation: secret pattern file must not be indexed"

    retriever = QdrantRetriever()
    retriever._client = qdrant

    def search(role: str, query: str, top_k: int = 5):
        request = SimpleNamespace(project_id=project_id, workspace_id=workspace_id, role=role, query=query, task=query, top_k=top_k, source_types=[], required_source_types=[], path_prefixes=[], include_original_text=True, include_translated_text=True)
        return retriever.search_chunks(request, assert_role_allowed(role, top_k), query_text=query)

    cases = {
        "technical-lead": ("kiến trúc RAG API deployment", {"docs/architecture/rag.md", "docs/api/search.md", "docs/deployment/docker-compose.md"}, set()),
        "account-manager": ("tiến độ roadmap status release note", {"docs/client/roadmap.md"}, {"src/backend.py"}),
        "devops": ("Docker Compose deployment", {"docs/deployment/docker-compose.md"}, set()),
        "designer": ("user flow giao diện UI spec", {"docs/design/user-flow.md"}, {"src/backend.py"}),
    }
    for role, (query, required_paths, forbidden_paths) in cases.items():
        result_paths = {result["path"] for result in search(role, query)}
        assert required_paths & result_paths, f"role/source violation for {role}: expected one of {required_paths}, got {result_paths}"
        assert not (forbidden_paths & result_paths), f"role/source violation for {role}: forbidden paths returned {forbidden_paths & result_paths}"

    assert any(result["path"] == "docs/architecture/rag.md" for result in search("technical-lead", "kiến trúc RAG")), "source violation: VI query must retrieve EN docs"
    assert any(result["path"] == "docs/design/user-flow.md" for result in search("designer", "user flow UI")), "source violation: EN query must retrieve VI-capable docs"
