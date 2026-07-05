from __future__ import annotations

from typing import Any
from uuid import uuid4
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from ..auth import require_admin_token, require_api_key
from ..config import settings
from ..redis_client import INDEX_QUEUE_KEY, SEARCH_CACHE_TTL_SECONDS, RagRedis, get_redis, stable_hash
from ..role_policy import assert_role_allowed, assert_source_types_allowed, build_qdrant_filter, load_role_policy
from ..reranker import rerank
from ..retriever import search_chunks
from ..schemas import AdminDashboardResponse, IndexWorkspaceRequest, SearchRequest
from ..translator import detect_language, translate_vi_to_en

router = APIRouter(prefix="/v1/admin", tags=["admin"], dependencies=[Depends(require_api_key)])
admin_router = APIRouter(dependencies=[Depends(require_admin_token)])
VECTOR_SIZE = 384
RECENT_JOB_LIMIT = 10
INDEX_JOB_PREFIX = RagRedis.index_job_key("")
INDEX_JOB_LIST_LIMIT = 100


def _model_to_plain(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", exclude_none=True)
    if hasattr(value, "dict"):
        return value.dict(exclude_none=True)
    if isinstance(value, list):
        return [_model_to_plain(item) for item in value]
    if isinstance(value, dict):
        return {key: _model_to_plain(item) for key, item in value.items()}
    return value


def _search_cache_lookup(key: str) -> dict[str, Any] | None:
    try:
        return get_redis().get_json(key)
    except Exception:
        return None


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


def _normalize_job(key: str, payload: Any, ttl_seconds: int | None = None) -> dict[str, Any]:
    if not isinstance(payload, dict):
        payload = {"value": payload}
    job_id = key.removeprefix(INDEX_JOB_PREFIX)
    errors = payload.get("errors")
    errors_count = len(errors) if isinstance(errors, list) else int(payload.get("errors_count") or 0)
    return {
        "key": key,
        "job_id": str(payload.get("job_id") or job_id),
        "project_id": payload.get("project_id"),
        "workspace_id": payload.get("workspace_id"),
        "status": payload.get("status"),
        "files_scanned": int(payload.get("files_scanned") or 0),
        "files_indexed": int(payload.get("files_indexed") or 0),
        "chunks_indexed": int(payload.get("chunks_indexed") or 0),
        "files_skipped_secret": int(payload.get("files_skipped_secret") or 0),
        "errors_count": errors_count,
        "created_at": payload.get("created_at"),
        "updated_at": payload.get("updated_at"),
        "queued_at": payload.get("queued_at"),
        "started_at": payload.get("started_at"),
        "finished_at": payload.get("finished_at"),
        "duration_ms": payload.get("duration_ms"),
        "ttl_seconds": ttl_seconds,
        **payload,
    }


def _index_jobs(redis: RagRedis, *, project_id: str | None = None, workspace_id: str | None = None, status: str | None = None, limit: int = INDEX_JOB_LIST_LIMIT) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    try:
        for raw_key in redis.client.scan_iter(match=f"{INDEX_JOB_PREFIX}*"):
            key = _decode(raw_key)
            job = _normalize_job(key, redis.get_json(key) or {}, redis.client.ttl(key))
            if project_id and job.get("project_id") != project_id:
                continue
            if workspace_id and job.get("workspace_id") != workspace_id:
                continue
            if status and job.get("status") != status:
                continue
            jobs.append(job)
    except Exception:
        return jobs
    return sorted(jobs, key=lambda item: str(item.get("updated_at") or item.get("finished_at") or item.get("started_at") or item.get("created_at") or item.get("queued_at") or item.get("job_id") or ""), reverse=True)[:limit]


def _recent_jobs(redis: RagRedis) -> list[dict[str, Any]]:
    return _index_jobs(redis, limit=RECENT_JOB_LIMIT)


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


@admin_router.get("/index-jobs")
def list_index_jobs(
    project_id: str | None = Query(default=None),
    workspace_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=INDEX_JOB_LIST_LIMIT, ge=1, le=500),
) -> dict[str, Any]:
    redis = get_redis()
    return {"jobs": _index_jobs(redis, project_id=project_id, workspace_id=workspace_id, status=status, limit=limit)}


@admin_router.get("/index-jobs/{job_id}")
def get_index_job(job_id: str) -> dict[str, Any]:
    redis = get_redis()
    key = RagRedis.index_job_key(job_id)
    payload = redis.get_json(key)
    if payload is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Index job not found")
    return _normalize_job(key, payload, redis.client.ttl(key))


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


@admin_router.post("/inspect-query")
def inspect_query(request: SearchRequest) -> dict[str, Any]:
    policy = assert_role_allowed(request.role, request.top_k)
    assert_source_types_allowed(request.role, request.source_types)
    detected_language = detect_language(request.query)
    translated = bool(request.translate_query and detected_language == "vi")
    translation = translate_vi_to_en(request.query) if translated else None
    query_en = translation["translated_text"] if translation else request.query
    cache_key = RagRedis.search_key(
        request.project_id,
        request.role,
        stable_hash({"request": request.model_dump(), "query_en": query_en}),
    )
    cached_payload = _search_cache_lookup(cache_key)
    source_types = request.source_types
    qdrant_filter = build_qdrant_filter(
        role=request.role,
        project_id=request.project_id,
        workspace_id=request.workspace_id,
        source_types=source_types,
        path_prefixes=request.path_prefixes,
        policy=policy,
    )
    raw_candidates = search_chunks(request, policy, query_text=query_en)
    reranked_results = rerank(raw_candidates, query_text=query_en, request=request)
    return {
        "query_original": request.query,
        "detected_language": detected_language,
        "query_en": query_en,
        "translation": translation,
        "cache": {
            "key": cache_key,
            "hit": cached_payload is not None,
            "status": "hit" if cached_payload is not None else "miss",
            "ttl_seconds": SEARCH_CACHE_TTL_SECONDS,
            "cached_result_count": len(cached_payload.get("results", [])) if isinstance(cached_payload, dict) else 0,
        },
        "role_policy": {"role": request.role, "applied": policy},
        "qdrant_filters": _model_to_plain(qdrant_filter),
        "raw_candidates": raw_candidates,
        "reranked_results": reranked_results,
        "score_explanations": [
            {
                "id": result.get("id"),
                "path": result.get("path"),
                "chunk_index": result.get("chunk_index"),
                "score": result.get("score"),
                "score_explanation": result.get("score_explanation", {}),
            }
            for result in reranked_results
        ],
    }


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
    now = datetime.now(timezone.utc).isoformat()
    if not redis.acquire_index_lock(request.project_id, job_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Indexing already running for project_id")
    job = {"job_id": job_id, **request.model_dump(), "force_recreate": True, "queued_at": now}
    redis.set_json(
        RagRedis.index_job_key(job_id),
        {"job_id": job_id, **request.model_dump(), "status": "queued", "admin": True, "force_recreate": True, "queued_at": now, "created_at": now, "updated_at": now},
        24 * 60 * 60,
    )
    redis.enqueue_index_job(job)
    return {"job_id": job_id, "status": "queued", "project_id": request.project_id, "workspace_id": request.workspace_id, "force_recreate": True}


router.include_router(admin_router)
