from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from ..auth import require_admin_token, require_api_key
from ..config import settings
from ..redis_client import INDEX_QUEUE_KEY, RagRedis, get_redis
from ..role_policy import load_role_policy
from ..schemas import AdminDashboardResponse, IndexWorkspaceRequest

router = APIRouter(prefix="/v1/admin", tags=["admin"], dependencies=[Depends(require_api_key)])
admin_router = APIRouter(dependencies=[Depends(require_admin_token)])
VECTOR_SIZE = 384
RECENT_JOB_LIMIT = 10


def _decode(value: Any) -> Any:
    return value.decode("utf-8") if isinstance(value, bytes) else value


def _redis_health(redis: RagRedis) -> dict[str, Any]:
    try:
        redis.client.ping()
        return {"status": "ok"}
    except Exception as exc:
        return {"status": "unavailable", "error": exc.__class__.__name__}


def _qdrant_client() -> QdrantClient:
    return QdrantClient(url=settings.qdrant_url, timeout=settings.request_timeout_seconds)


def _qdrant_health(client: QdrantClient) -> dict[str, Any]:
    try:
        client.get_collections()
        return {"status": "ok"}
    except Exception as exc:
        return {"status": "unavailable", "error": exc.__class__.__name__}


def _queue_length(redis: RagRedis) -> int | None:
    try:
        return int(redis.client.llen(INDEX_QUEUE_KEY))
    except Exception:
        return None


def _index_locks(redis: RagRedis) -> list[dict[str, Any]]:
    locks: list[dict[str, Any]] = []
    try:
        for raw_key in redis.client.scan_iter(match="rag:index:lock:*"):
            key = _decode(raw_key)
            owner = _decode(redis.client.get(key))
            locks.append({"key": key, "project_id": key.removeprefix("rag:index:lock:"), "owner": owner, "ttl_seconds": redis.client.ttl(key)})
    except Exception:
        return locks
    return sorted(locks, key=lambda item: item["key"])


def _recent_jobs(redis: RagRedis) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    try:
        for raw_key in redis.client.scan_iter(match="rag:index:job:*"):
            key = _decode(raw_key)
            payload = redis.get_json(key) or {}
            if not isinstance(payload, dict):
                payload = {"value": payload}
            jobs.append({"key": key, "job_id": key.removeprefix("rag:index:job:"), "ttl_seconds": redis.client.ttl(key), **payload})
    except Exception:
        return jobs
    return sorted(jobs, key=lambda item: str(item.get("updated_at") or item.get("created_at") or item.get("job_id") or ""), reverse=True)[:RECENT_JOB_LIMIT]


def _qdrant_count(client: QdrantClient) -> int | None:
    try:
        result = client.count(collection_name=settings.qdrant_collection, exact=False)
        return int(result.count)
    except Exception:
        return None


@router.get("/ready")
def ready() -> dict:
    policy = load_role_policy()
    return {"status": "ready", "roles": sorted(policy.get("roles", {}).keys())}


@admin_router.get("/dashboard", response_model=AdminDashboardResponse)
def dashboard() -> AdminDashboardResponse:
    redis = get_redis()
    qdrant = _qdrant_client()
    return AdminDashboardResponse(
        collection=settings.qdrant_collection,
        queue_length=_queue_length(redis),
        locks=_index_locks(redis),
        recent_jobs=_recent_jobs(redis),
        health={"redis": _redis_health(redis), "qdrant": _qdrant_health(qdrant)},
        vector_count=_qdrant_count(qdrant),
    )


@admin_router.post("/reset-index")
def reset_index() -> dict:
    client = _qdrant_client()
    try:
        client.delete_collection(collection_name=settings.qdrant_collection)
    except Exception:
        # Qdrant returns an error if the collection does not exist; the desired state is still empty.
        pass
    client.create_collection(
        collection_name=settings.qdrant_collection,
        vectors_config=qm.VectorParams(size=VECTOR_SIZE, distance=qm.Distance.COSINE),
    )
    return {"status": "reset", "collection": settings.qdrant_collection}


@admin_router.post("/reindex-workspace")
def reindex_workspace(request: IndexWorkspaceRequest) -> dict:
    redis = get_redis()
    job_id = f"idx_{uuid4().hex}"
    if not redis.acquire_index_lock(request.project_id, job_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Indexing already running for project_id")
    job = {"job_id": job_id, **request.model_dump(), "force_recreate": True}
    redis.set_json(RagRedis.index_job_key(job_id), {"status": "queued", "project_id": request.project_id, "admin": True, "force_recreate": True}, 24 * 60 * 60)
    redis.enqueue_index_job(job)
    return {"job_id": job_id, "status": "queued", "project_id": request.project_id, "workspace_id": request.workspace_id, "force_recreate": True}


router.include_router(admin_router)
