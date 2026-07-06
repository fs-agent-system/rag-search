import pytest

pytestmark = pytest.mark.legacy_rag

from pathlib import Path

from rag_worker.scanner import scan_workspace_with_metadata
from rag_worker.source_policy import SourcePolicy


ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "config" / "legacy-rag" / "source-policy.yml"
ROLE_POLICY = ROOT / "config" / "shared" / "role-policy.yml"


def load_policy() -> SourcePolicy:
    return SourcePolicy.from_file(POLICY, ROLE_POLICY)


def test_env_example_allowed_with_required_metadata():
    decision = load_policy().evaluate(".env.example")

    assert decision.allowed
    assert decision.metadata()["source_type"] == "env_example"
    assert decision.metadata()["security_level"] == "internal"
    assert decision.metadata()["file_ext"] == ".example"
    assert "devops" in decision.metadata()["role_scopes"]


def test_real_env_denied():
    decision = load_policy().evaluate(".env")

    assert decision.denied


def test_known_source_types_classified():
    policy = load_policy()

    assert policy.metadata_for("docker-compose.yml")["source_type"] == "devops_config"
    assert policy.metadata_for("infra/nginx/site.conf")["source_type"] == "devops_config"
    assert policy.metadata_for("docs/design/system.md")["source_type"] == "design"
    assert policy.metadata_for("docs/client/brief.md")["source_type"] == "client_brief"
    assert policy.metadata_for("db/migrations/001_init.py")["source_type"] == "migration"
    assert policy.metadata_for("schema/tables.sql")["source_type"] == "db_schema"


def test_unknown_defaults_to_safe_internal_not_public():
    metadata = load_policy().metadata_for("notes/random.weird")

    assert metadata["source_type"] == "unknown"
    assert metadata["security_level"] == "internal"
    assert "default_safe" in metadata["tags"]


def test_denied_files_are_not_returned_by_scanner(tmp_path):
    (tmp_path / ".env").write_text("SECRET=1", encoding="utf-8")
    (tmp_path / ".env.example").write_text("SECRET=", encoding="utf-8")

    scanned = scan_workspace_with_metadata(str(tmp_path), load_policy())

    assert [path.name for path, _metadata in scanned] == [".env.example"]
    assert scanned[0][1]["source_type"] == "env_example"
    assert scanned[0][1]["security_level"] == "internal"


def test_denied_source_policy_decision_has_security_context():
    decision = load_policy().evaluate(".env")

    assert decision.denied, "security violation: .env must be denied by source policy"
    assert decision.security_level == "secret", "security violation: denied .env should identify secret level"
    assert decision.rule_index == 0, "source violation: denial should identify matching source-policy rule"
