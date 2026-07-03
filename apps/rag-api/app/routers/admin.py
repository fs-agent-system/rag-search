from fastapi import APIRouter, Depends

from ..auth import require_api_key
from ..role_policy import load_role_policy

router = APIRouter(prefix="/v1/admin", tags=["admin"], dependencies=[Depends(require_api_key)])


@router.get("/ready")
def ready() -> dict:
    policy = load_role_policy()
    return {"status": "ready", "roles": sorted(policy.get("roles", {}).keys())}
