import yaml
from fastapi import HTTPException

from .config import settings


def load_role_policy() -> dict:
    with open(settings.role_policy_path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def assert_role_allowed(role: str, top_k: int) -> dict:
    roles = load_role_policy().get("roles", {})
    policy = roles.get(role)
    if not policy:
        raise HTTPException(status_code=403, detail=f"Unknown role: {role}")
    if top_k > policy.get("max_top_k", top_k):
        raise HTTPException(status_code=400, detail=f"top_k exceeds role max_top_k={policy['max_top_k']}")
    return policy
