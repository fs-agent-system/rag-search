from fastapi import APIRouter
from qdrant_client import QdrantClient
from redis import Redis

from ..config import settings

router = APIRouter(prefix="/v1", tags=["health"])


def _check_qdrant() -> dict:
    try:
        client = QdrantClient(url=settings.qdrant_url, timeout=settings.request_timeout_seconds)
        client.get_collections()
        return {"status": "ok"}
    except Exception as exc:
        return {"status": "unavailable", "error": exc.__class__.__name__}


def _check_redis() -> dict:
    try:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=settings.request_timeout_seconds, socket_timeout=settings.request_timeout_seconds)
        client.ping()
        return {"status": "ok"}
    except Exception as exc:
        return {"status": "unavailable", "error": exc.__class__.__name__}


@router.get("/health")
def health() -> dict:
    qdrant = _check_qdrant()
    redis = _check_redis()
    overall = "ok" if qdrant["status"] == "ok" and redis["status"] == "ok" else "degraded"
    return {"status": overall, "service": settings.app_name, "version": settings.app_version, "qdrant": qdrant, "redis": redis}
