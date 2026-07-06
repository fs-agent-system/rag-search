from functools import lru_cache
from pathlib import Path
from typing import Iterable

import yaml
from fastapi import HTTPException
from qdrant_client.http import models as qm

from .config import settings

_REQUIRED_ROLE_KEYS = {
    "allowed_source_types",
    "denied_security_levels",
    "max_top_k",
    "max_context_tokens",
}
_REQUIRED_ROLES = {
    "technical-lead",
    "developer-backend",
    "developer-frontend",
    "qa-tester",
    "devops",
    "designer",
    "account-manager",
}
_LIST_ROLE_KEYS = {
    "allowed_source_types",
    "denied_source_types",
    "allowed_path_prefixes",
    "denied_security_levels",
}


@lru_cache(maxsize=1)
def load_role_policy() -> dict:
    path = Path(settings.role_policy_path)
    if not path.exists():
        raise RuntimeError(f"Role policy file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        policy = yaml.safe_load(fh) or {}
    validate_role_policy(policy)
    return policy


def validate_role_policy(policy: dict) -> None:
    roles = policy.get("roles")
    if not isinstance(roles, dict) or not roles:
        raise RuntimeError("Role policy must define a non-empty 'roles' map")

    missing_roles = _REQUIRED_ROLES - set(roles)
    if missing_roles:
        raise RuntimeError(f"Role policy missing role definitions: {', '.join(sorted(missing_roles))}")

    for role, spec in roles.items():
        if not isinstance(spec, dict):
            raise RuntimeError(f"Role policy for {role!r} must be a map")
        missing = _REQUIRED_ROLE_KEYS - set(spec)
        if missing:
            raise RuntimeError(f"Role policy for {role!r} missing keys: {', '.join(sorted(missing))}")
        for key in _LIST_ROLE_KEYS & set(spec):
            if not isinstance(spec[key], list):
                raise RuntimeError(f"Role policy key {key!r} for {role!r} must be a list")
        if not spec["allowed_source_types"]:
            raise RuntimeError(f"Role policy for {role!r} must allow at least one source type")
        for key in ("max_top_k", "max_context_tokens"):
            if not isinstance(spec[key], int) or spec[key] < 1:
                raise RuntimeError(f"Role policy key {key!r} for {role!r} must be a positive integer")


def _policy_for_role(role: str) -> dict:
    policy = load_role_policy().get("roles", {}).get(role)
    if not policy:
        raise HTTPException(status_code=403, detail="Unknown role")
    return policy


def _normalize_requested(values: Iterable[str] | None) -> set[str]:
    return {value for value in (values or []) if value}


def _allowed_source_types(policy: dict, requested_source_types: Iterable[str] | None = None) -> list[str]:
    allowed = set(policy.get("allowed_source_types", [])) - set(policy.get("denied_source_types", []))
    requested = _normalize_requested(requested_source_types)
    if requested:
        rejected = sorted(requested - allowed)
        if rejected:
            raise HTTPException(
                status_code=403,
                detail={"message": "Source type not allowed for role", "source_types": rejected},
            )
        allowed &= requested
    return sorted(allowed)


def _allowed_path_prefixes(policy: dict, requested_path_prefixes: Iterable[str] | None = None) -> list[str]:
    configured = [prefix for prefix in policy.get("allowed_path_prefixes", []) if prefix]
    requested = [prefix for prefix in (requested_path_prefixes or []) if prefix]
    if not configured:
        return sorted(set(requested))
    if not requested:
        return sorted(set(configured))

    rejected = sorted(
        {prefix for prefix in requested if not any(prefix.startswith(allowed) for allowed in configured)}
    )
    if rejected:
        raise HTTPException(
            status_code=403,
            detail={"message": "Path prefix not allowed for role", "path_prefixes": rejected},
        )
    return sorted(set(requested))


def assert_role_allowed(role: str, top_k: int) -> dict:
    policy = _policy_for_role(role)
    if top_k > policy.get("max_top_k", top_k):
        raise HTTPException(
            status_code=400,
            detail=f"top_k exceeds role max_top_k={policy['max_top_k']}",
        )
    return policy


def assert_source_types_allowed(role: str, requested_source_types: Iterable[str]) -> None:
    _allowed_source_types(_policy_for_role(role), requested_source_types)


def validate_search_request(role: str, source_types: Iterable[str] | None = None, top_k: int = 1) -> dict:
    policy = assert_role_allowed(role, top_k)
    _allowed_source_types(policy, source_types)
    return policy


def allowed_source_types_for_policy(policy: dict, requested_source_types: Iterable[str] | None = None) -> list[str]:
    return _allowed_source_types(policy, requested_source_types)


def build_qdrant_filter(
    role: str,
    project_id: str,
    workspace_id: str,
    source_types: Iterable[str] | None = None,
    path_prefixes: Iterable[str] | None = None,
    policy: dict | None = None,
) -> qm.Filter:
    policy = policy or _policy_for_role(role)
    allowed_source_types = _allowed_source_types(policy, source_types)
    allowed_path_prefixes = _allowed_path_prefixes(policy, path_prefixes)

    must: list = [
        qm.FieldCondition(key="project_id", match=qm.MatchValue(value=project_id)),
        qm.FieldCondition(key="workspace_id", match=qm.MatchValue(value=workspace_id)),
        qm.FieldCondition(key="source_type", match=qm.MatchAny(any=allowed_source_types)),
    ]
    if allowed_path_prefixes:
        must.append(
            qm.Filter(
                should=[
                    qm.FieldCondition(key="path", match=qm.MatchText(text=prefix))
                    for prefix in allowed_path_prefixes
                ]
            )
        )

    denied_levels = policy.get("denied_security_levels", [])
    must_not = (
        [qm.FieldCondition(key="security_level", match=qm.MatchAny(any=denied_levels))]
        if denied_levels
        else None
    )
    return qm.Filter(must=must, must_not=must_not)
