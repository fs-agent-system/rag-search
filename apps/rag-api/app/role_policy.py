from functools import lru_cache
from pathlib import Path
from typing import Iterable

import yaml
from fastapi import HTTPException

from .config import settings

_REQUIRED_ROLE_KEYS = {"allowed_source_types", "denied_security_levels", "max_top_k", "max_context_tokens"}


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
    for role, spec in roles.items():
        if not isinstance(spec, dict):
            raise RuntimeError(f"Role policy for {role!r} must be a map")
        missing = _REQUIRED_ROLE_KEYS - set(spec)
        if missing:
            raise RuntimeError(f"Role policy for {role!r} missing keys: {', '.join(sorted(missing))}")
        if not isinstance(spec["allowed_source_types"], list) or not spec["allowed_source_types"]:
            raise RuntimeError(f"Role policy for {role!r} must allow at least one source type")


def assert_role_allowed(role: str, top_k: int) -> dict:
    roles = load_role_policy().get("roles", {})
    policy = roles.get(role)
    if not policy:
        raise HTTPException(status_code=403, detail="Unknown role")
    if top_k > policy.get("max_top_k", top_k):
        raise HTTPException(status_code=400, detail=f"top_k exceeds role max_top_k={policy['max_top_k']}")
    return policy


def assert_source_types_allowed(role: str, requested_source_types: Iterable[str]) -> None:
    policy = assert_role_allowed(role, top_k=1)
    denied = set(policy.get("denied_source_types", []))
    allowed = set(policy.get("allowed_source_types", []))
    requested = set(requested_source_types)
    rejected = sorted((requested - allowed) | (requested & denied))
    if rejected:
        raise HTTPException(status_code=403, detail={"message": "Source type not allowed for role", "source_types": rejected})


def allowed_source_types_for_policy(policy: dict, requested_source_types: Iterable[str] | None = None) -> list[str]:
    allowed = set(policy.get("allowed_source_types", [])) - set(policy.get("denied_source_types", []))
    if requested_source_types:
        requested = set(requested_source_types)
        rejected = sorted(requested - allowed)
        if rejected:
            raise HTTPException(status_code=403, detail={"message": "Source type not allowed for role", "source_types": rejected})
        allowed &= requested
    return sorted(allowed)
