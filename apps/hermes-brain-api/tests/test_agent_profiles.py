import pytest

pytestmark = pytest.mark.hermes_brain

from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[3]
AGENT_PROFILES = ROOT / "config" / "shared" / "agent-profiles.yml"
ROLE_POLICY = ROOT / "config" / "shared" / "role-policy.yml"

REQUIRED_ROLES = {
    "technical-lead",
    "developer-backend",
    "developer-frontend",
    "qa-tester",
    "devops",
    "designer",
    "account-manager",
}


def load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def test_agent_profiles_define_all_required_roles():
    profiles = load_yaml(AGENT_PROFILES)

    assert set(profiles["roles"]) == REQUIRED_ROLES


def test_common_guidelines_require_wiki_first_citations_and_secret_safety():
    profiles = load_yaml(AGENT_PROFILES)
    guidelines = "\n".join(profiles["common_guidelines"])

    assert "wiki_search" in guidelines
    assert "wiki_context_pack" in guidelines
    assert "compiled wiki context" in guidelines
    assert "Qdrant/vector results as secondary only" in guidelines
    assert profiles["deprecated_tool_aliases"]["project_rag_search"] == "wiki_search"
    assert profiles["deprecated_tool_aliases"]["project_rag_context_pack"] == "wiki_context_pack"
    assert "cite source file paths" in guidelines
    assert "missing" in guidelines
    assert "secrets" in guidelines


def test_role_workflows_are_wiki_first_and_role_scoped():
    profiles = load_yaml(AGENT_PROFILES)
    role_policy = load_yaml(ROLE_POLICY)["roles"]

    for role, profile in profiles["roles"].items():
        workflow = "\n".join(profile["workflow"])
        preferred_source_types = set(profile["preferred_source_types"])
        allowed_source_types = set(role_policy[role]["allowed_source_types"]) - set(role_policy[role].get("denied_source_types", []))

        assert "wiki_search" in workflow
        assert "wiki_context_pack" in workflow
        assert "project_rag_" not in workflow
        assert "Cite source paths" in workflow or "Cite source paths" in profile["prompt"]
        assert preferred_source_types <= allowed_source_types


def test_account_manager_profile_does_not_request_denied_context():
    profiles = load_yaml(AGENT_PROFILES)
    account_manager = profiles["roles"]["account-manager"]
    workflow = "\n".join(account_manager["workflow"])

    assert "Do not access source code, logs, DB schema, devops config, or internal-only context" in workflow
