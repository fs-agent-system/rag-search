from __future__ import annotations

import pytest

pytestmark = pytest.mark.legacy_rag

from fastapi import HTTPException

from rag_api.role_policy import (
    allowed_source_types_for_policy,
    assert_role_allowed,
    build_qdrant_filter,
    validate_role_policy,
)


def test_role_policy_rejects_unknown_role_with_clear_role_failure():
    with pytest.raises(HTTPException) as exc:
        assert_role_allowed("not-a-role", 1)

    assert exc.value.status_code == 403, "role violation: unknown role must be forbidden"
    assert "Unknown role" in str(exc.value.detail), "role violation: failure must identify role problem"


def test_account_manager_cannot_request_source_code():
    policy = assert_role_allowed("account-manager", 3)

    with pytest.raises(HTTPException) as exc:
        allowed_source_types_for_policy(policy, ["source"])

    assert exc.value.status_code == 403, "source violation: account-manager must not request source code"
    assert exc.value.detail["message"] == "Source type not allowed for role"
    assert exc.value.detail["source_types"] == ["source"]


def test_build_qdrant_filter_blocks_denied_security_levels():
    policy = assert_role_allowed("designer", 3)
    qfilter = build_qdrant_filter("designer", "proj", "ws", policy=policy)

    denied = qfilter.must_not[0].match.any
    assert "secret" in denied, "security violation: role filter must exclude secret content"
    assert "credential" in denied, "security violation: role filter must exclude credential content"


def test_devops_path_prefix_scope_is_enforced():
    with pytest.raises(HTTPException) as exc:
        build_qdrant_filter("devops", "proj", "ws", path_prefixes=["backend/"])

    assert exc.value.status_code == 403, "source violation: devops path scope must be enforced"
    assert exc.value.detail["path_prefixes"] == ["backend/"]


def test_policy_validation_requires_all_roles_and_positive_limits():
    with pytest.raises(RuntimeError) as exc:
        validate_role_policy({"roles": {"technical-lead": {}}})

    assert "missing role definitions" in str(exc.value), "role violation: validation must name missing roles"
