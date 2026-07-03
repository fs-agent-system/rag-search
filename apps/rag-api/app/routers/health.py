from fastapi import APIRouter

from ..config import settings

router = APIRouter(prefix="/v1", tags=["health"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "service": settings.app_name, "qdrant": "configured", "redis": "configured", "version": settings.app_version}
