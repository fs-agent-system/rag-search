import pytest

pytestmark = pytest.mark.hermes_brain

import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
app_root = str(APP_ROOT)
if app_root in sys.path:
    sys.path.remove(app_root)
sys.path.insert(0, app_root)
for module_name in list(sys.modules):
    if module_name == "app" or module_name.startswith("app."):
        del sys.modules[module_name]

from fastapi.testclient import TestClient

from hermes_brain_api.config import Settings, settings
from hermes_brain_api.main import create_app

API_HEADERS = {"authorization": "Bearer change-me"}
ADMIN_HEADERS = {**API_HEADERS, "x-admin-token": "change-me-admin"}


def test_non_development_rejects_placeholder_runtime_secrets():
    config = Settings(
        HERMES_BRAIN_ENV="production",
        HERMES_BRAIN_API_KEY="change-me",
        HERMES_BRAIN_ADMIN_TOKEN="change-me-admin",
    )

    with pytest.raises(RuntimeError, match="replace placeholder secret value") as exc_info:
        config.validate_runtime_secrets()

    message = str(exc_info.value)
    assert "HERMES_BRAIN_API_KEY" in message
    assert "HERMES_BRAIN_ADMIN_TOKEN" in message


def test_development_allows_placeholder_runtime_secrets():
    config = Settings(
        HERMES_BRAIN_ENV="development",
        HERMES_BRAIN_API_KEY="change-me",
        HERMES_BRAIN_ADMIN_TOKEN="change-me-admin",
    )

    config.validate_runtime_secrets()


def test_health_reports_hermes_brain_api():
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "hermes-brain-api"
    assert response.json()["port"] == 9715


def test_recall_reads_compiled_wiki_before_fallback(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    page_dir = brain / "wiki" / "decisions"
    page_dir.mkdir(parents=True)
    (page_dir / "ADR-0001-use-agentic-wiki.md").write_text(
        "---\npage_id: adr-0001-use-agentic-wiki\ntitle: ADR-0001: Use Agentic Wiki\nsummary: Hermes uses compiled wiki first.\nconfidence: high\nlast_verified: 2026-07-05\n---\n# ADR\nCompiled wiki memory is primary.",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())

    response = client.post("/wiki/recall", headers=API_HEADERS, json={"query": "compiled wiki memory", "max_pages": 1})

    assert response.status_code == 200
    body = response.json()
    assert body["pages"][0]["page_id"] == "adr-0001-use-agentic-wiki"
    assert "Compiled wiki memory is primary" in body["answer_context"]
    assert "compiled wiki pages were read first" in body["warnings"][0]


def test_read_endpoints_require_api_key(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    wiki = brain / "wiki" / "architecture"
    wiki.mkdir(parents=True)
    (wiki / "memory-layer.md").write_text("---\nid: architecture-memory-layer\ntitle: Memory Layer\nconfidence: high\nlast_verified: 2026-07-05\n---\n# Memory", encoding="utf-8")
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())

    assert client.post("/wiki/recall", json={"query": "memory"}).status_code == 401
    assert client.post("/wiki/search", json={"query": "memory"}).status_code == 401
    assert client.get("/wiki/page/architecture-memory-layer").status_code == 401
    assert client.post("/wiki/verify-claim", json={"claim": "memory"}).status_code == 401

    assert client.post("/wiki/search", headers=API_HEADERS, json={"query": "memory"}).status_code == 200
    assert client.get("/wiki/page/architecture-memory-layer", headers=API_HEADERS).status_code == 200


def test_admin_endpoints_require_api_key_and_admin_token(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    (brain / "wiki").mkdir(parents=True)
    (brain / "lint").mkdir(parents=True)
    (brain / "lint" / "rules.yaml").write_text(Path("hermes-brain/lint/rules.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())
    ingest_payload = {"source_path": "raw/docs/auth.md", "source_type": "markdown_doc", "actor_role": "admin", "compile_mode": "append_only", "content": "safe source"}

    assert client.post("/sources/ingest", json=ingest_payload).status_code == 401
    assert client.post("/sources/ingest", headers=API_HEADERS, json=ingest_payload).status_code == 403
    assert client.post("/wiki/propose-patch", headers=API_HEADERS, json={"page_id": "missing", "actor_role": "admin", "reason": "test", "patch": "@@"}).status_code == 403
    assert client.post("/wiki/lint", headers=API_HEADERS, json={}).status_code == 403

    assert client.post("/sources/ingest", headers=ADMIN_HEADERS, json=ingest_payload).status_code == 200
    assert client.post("/wiki/lint", headers=ADMIN_HEADERS, json={}).status_code == 200


def test_sources_ingest_appends_raw_jsonl(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())
    payload = {"source_path": "raw/docs/hermes-rag-plan.md", "source_type": "markdown_doc", "actor_role": "project-coordinator", "compile_mode": "update_related_pages", "content": "safe source"}

    first = client.post("/sources/ingest", headers=ADMIN_HEADERS, json=payload)
    second = client.post("/sources/ingest", headers=ADMIN_HEADERS, json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    first_body = first.json()
    assert first_body["created_pages"] == []
    assert first_body["updated_pages"] == []
    assert "pending patch proposal" in first_body["lint_warnings"][0]
    raw_file = brain / "raw" / "ingested" / "raw-docs-hermes-rag-plan-md.jsonl"
    assert raw_file.exists()
    assert len(raw_file.read_text(encoding="utf-8").splitlines()) == 2
    assert len(list((brain / "proposals").glob("*.json"))) == 2


def test_sources_ingest_append_only_registers_raw_without_compile_proposal(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())
    payload = {"source_path": "raw/docs/notes.md", "source_type": "markdown_doc", "actor_role": "project-coordinator", "compile_mode": "append_only", "content": "safe source"}

    response = client.post("/sources/ingest", headers=ADMIN_HEADERS, json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["created_pages"] == []
    assert body["updated_pages"] == []
    assert body["lint_warnings"] == ["compile skipped; raw source registered only"]
    assert (brain / "raw" / "ingested" / "raw-docs-notes-md.jsonl").exists()
    assert not (brain / "proposals").exists()


def test_propose_patch_creates_pending_proposal_not_page_rewrite(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    page_dir = brain / "wiki" / "architecture"
    page_dir.mkdir(parents=True)
    page = page_dir / "memory-layer.md"
    page.write_text("# Memory\noriginal", encoding="utf-8")
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())

    response = client.post("/wiki/propose-patch", headers=ADMIN_HEADERS, json={"page_id": "memory-layer", "actor_role": "developer-backend", "reason": "review", "patch": "@@ patch @@"})

    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    assert page.read_text(encoding="utf-8") == "# Memory\noriginal"
    assert list((brain / "proposals").glob("*.json"))


def test_postgresql_schema_keeps_wiki_body_out_of_metadata_tables():
    schema = Path("apps/hermes-brain-api/sql/001_wiki_metadata.sql").read_text(encoding="utf-8")

    assert "CREATE TABLE IF NOT EXISTS wiki_sources" in schema
    assert "CREATE TABLE IF NOT EXISTS wiki_pages" in schema
    assert "CREATE TABLE IF NOT EXISTS wiki_patch_proposals" in schema
    assert "CREATE TABLE IF NOT EXISTS wiki_audit_events" in schema
    assert "CREATE TABLE IF NOT EXISTS wiki_verification_records" in schema
    wiki_pages_block = schema.split("CREATE TABLE IF NOT EXISTS wiki_pages", 1)[1].split(");", 1)[0]
    assert "content_hash" in wiki_pages_block
    assert "body" not in wiki_pages_block
    assert "content TEXT" not in wiki_pages_block


def test_wiki_lint_reports_frontmatter_links_secrets_and_writes_report(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    wiki = brain / "wiki"
    wiki.mkdir(parents=True)
    (brain / "lint").mkdir(parents=True)
    (brain / "lint" / "rules.yaml").write_text(Path("hermes-brain/lint/rules.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    (wiki / "bad.md").write_text(
        "---\nid: bad\ntype: unknown\nstatus: active\nowner: qa\nsource_refs: []\nrelated_pages:\n  - '[[missing/page]]'\nconfidence: certain\nlast_verified: 2026-01-01\n---\n# Bad\napi_key=abc123",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())

    response = client.post("/wiki/lint", headers=ADMIN_HEADERS, json={})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "error"
    rule_ids = {issue["rule_id"] for issue in body["issues"]}
    assert "invalid-page-type" in rule_ids
    assert "invalid-confidence" in rule_ids
    assert "required-source-refs" in rule_ids
    assert "broken-wikilink" in rule_ids
    assert "no-secret-pattern" in rule_ids
    assert body["report_path"].startswith(".hermes-runtime/lint-reports/wiki-lint-")
    assert (brain / body["report_path"]).exists()

    no_write_response = client.post("/wiki/lint", headers=ADMIN_HEADERS, json={"write_report": False})

    assert no_write_response.status_code == 200
    assert no_write_response.json()["report_path"] is None


def test_wiki_lint_accepts_valid_page_and_verify_claim_needs_high_confidence(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    wiki = brain / "wiki" / "architecture"
    wiki.mkdir(parents=True)
    (brain / "lint").mkdir(parents=True)
    (brain / "lint" / "rules.yaml").write_text(Path("hermes-brain/lint/rules.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    (wiki / "memory-layer.md").write_text(
        "---\nid: architecture-memory-layer\ntitle: Memory Layer\ntype: architecture\nstatus: active\nowner: technical-lead\nsource_refs:\n  - raw/docs/memory.md\nrelated_pages: []\nconfidence: medium\nlast_verified: 2026-07-05\n---\n# Memory Layer\nHermes memory uses compiled wiki evidence.",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())

    lint_response = client.post("/wiki/lint", headers=ADMIN_HEADERS, json={"page_id": "architecture-memory-layer"})
    verify_response = client.post("/wiki/verify-claim", headers=API_HEADERS, json={"claim": "compiled wiki evidence", "max_pages": 1})

    assert lint_response.status_code == 200
    assert lint_response.json()["status"] == "ok"
    assert verify_response.status_code == 200
    assert verify_response.json()["verdict"] == "needs_review"
    assert verify_response.json()["pages"][0]["page_id"] == "architecture-memory-layer"


def test_verify_claim_requires_high_confidence_and_strong_evidence_match(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    wiki = brain / "wiki" / "architecture"
    wiki.mkdir(parents=True)
    (wiki / "auth.md").write_text(
        "---\n"
        "id: architecture-auth\n"
        "title: Authentication\n"
        "type: architecture\n"
        "status: active\n"
        "owner: backend\n"
        "source_ref: raw/docs/auth.md\n"
        "confidence: high\n"
        "last_verified: 2026-07-05\n"
        "---\n"
        "# Authentication\n"
        "Hermes Brain requires API keys for protected endpoints.",
        encoding="utf-8",
    )
    (wiki / "deployment.md").write_text(
        "---\n"
        "id: architecture-deployment\n"
        "title: Deployment\n"
        "type: architecture\n"
        "status: active\n"
        "owner: backend\n"
        "confidence: high\n"
        "last_verified: 2026-07-05\n"
        "---\n"
        "# Deployment\n"
        "Deployment notes mention endpoints but do not confirm the claim.",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())

    supported_response = client.post("/wiki/verify-claim", headers=API_HEADERS, json={"claim": "Hermes Brain requires API keys for protected endpoints", "max_pages": 1})
    review_response = client.post("/wiki/verify-claim", headers=API_HEADERS, json={"claim": "Deployment endpoints require hardware attestation", "max_pages": 1})

    assert supported_response.status_code == 200
    assert supported_response.json()["verdict"] == "supported"
    assert review_response.status_code == 200
    assert review_response.json()["verdict"] == "needs_review"
    assert "compiled wiki fallback found no exact or strong evidence match" in review_response.json()["warnings"][1]


def test_recall_ranking_uses_role_project_confidence_status_and_vietnamese_normalization(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    wiki = brain / "wiki" / "modules"
    wiki.mkdir(parents=True)
    (wiki / "backend-api.md").write_text(
        "---\n"
        "page_id: backend-api\n"
        "title: Backend API\n"
        "summary: Cach dang nhap cho backend.\n"
        "status: active\n"
        "owner: developer-backend\n"
        "project: hermes-agent-workflow\n"
        "confidence: high\n"
        "last_verified: 2026-07-05\n"
        "---\n"
        "# Backend API\n"
        "Quy trình đăng nhập dùng compiled wiki trước.",
        encoding="utf-8",
    )
    (wiki / "frontend-login.md").write_text(
        "---\n"
        "page_id: frontend-login\n"
        "title: Login UI\n"
        "summary: Dang nhap cho UI.\n"
        "status: draft\n"
        "owner: developer-frontend\n"
        "project: other-project\n"
        "confidence: low\n"
        "last_verified: 2026-07-05\n"
        "---\n"
        "# Login UI\n"
        "Quy trình đăng nhập dùng compiled wiki trước. Backend API Backend API Backend API.",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())

    response = client.post(
        "/wiki/recall",
        headers=API_HEADERS,
        json={"query": "cách đăng nhập", "role": "developer-backend", "project": "hermes-agent-workflow", "max_pages": 2},
    )

    assert response.status_code == 200
    pages = response.json()["pages"]
    assert [page["page_id"] for page in pages] == ["backend-api", "frontend-login"]


def test_search_ranking_prefers_title_page_id_over_body_and_active_high_confidence(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    wiki = brain / "wiki" / "decisions"
    wiki.mkdir(parents=True)
    (wiki / "target-title.md").write_text(
        "---\n"
        "page_id: adr-login-cache\n"
        "title: Login Cache Decision\n"
        "summary: Cache policy.\n"
        "status: accepted\n"
        "confidence: high\n"
        "last_verified: 2026-07-05\n"
        "---\n"
        "# Decision\n"
        "Short body.",
        encoding="utf-8",
    )
    (wiki / "body-only.md").write_text(
        "---\n"
        "page_id: unrelated\n"
        "title: Body Only\n"
        "summary: Body-only page.\n"
        "status: stale\n"
        "confidence: low\n"
        "last_verified: 2026-07-05\n"
        "---\n"
        "# Body\n"
        "login cache " * 20,
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "hermes_brain_path", brain)
    client = TestClient(create_app())

    response = client.post("/wiki/search", headers=API_HEADERS, json={"query": "login cache", "max_pages": 2})

    assert response.status_code == 200
    assert response.json()["pages"][0]["page_id"] == "adr-login-cache"
