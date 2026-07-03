from fastapi import APIRouter, Depends

from ..auth import require_api_key

router = APIRouter(prefix="/v1/admin", tags=["admin"], dependencies=[Depends(require_api_key)])


@router.get("/ready")
def ready() -> dict:
    return {"status": "ready"}
