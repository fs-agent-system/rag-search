from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from ..auth import require_admin_token, require_api_key
from ..config import settings
from ..metrics import metrics_snapshot
from ..redis_client import ADMIN_AUDIT_TTL_SECONDS, INDEX_JOB_TTL_SECONDS, INDEX_QUEUE_KEY, SEARCH_CACHE_TTL_SECONDS, RagRedis, get_redis, stable_hash
from ..role_policy import assert_role_allowed, assert_source_types_allowed, build_qdrant_filter, load_role_policy
from ..reranker import rerank
from ..retriever import search_chunks
from ..schemas import (
    AdminDashboardResponse,
    AdminIndexJobDetail,
    AdminIndexJobSummary,
    AdminIndexJobsResponse,
    AdminIntegrationStatus,
    AdminLogEntry,
    AdminManualActionRequest,
    AdminManualActionResponse,
    AdminQueryInspectRequest,
    AdminQueryInspectResponse,
    AdminReadyResponse,
    IndexWorkspaceRequest,
)
from ..translator import detect_language, translate_vi_to_en

router = APIRouter(prefix="/v1/admin", tags=["admin"], dependencies=[Depends(require_api_key)])
admin_router = APIRouter(dependencies=[Depends(require_admin_token)])
VECTOR_SIZE = 384
RECENT_JOB_LIMIT = 10
INDEX_JOB_PREFIX = RagRedis.index_job_key("")
INDEX_JOB_LIST_LIMIT = 100


def _mask_sensitive_text(value: str) -> str:
    masked = value
    for secret in (settings.api_key, settings.admin_token):
        if secret and secret != "change-me" and secret != "change-me-admin":
            masked = masked.replace(secret, "***")
    return masked


def _mask_url(value: str) -> str:
    try:
        parts = urlsplit(value)
    except Exception:
        return _mask_sensitive_text(value)
    netloc = parts.netloc
    if "@" in netloc:
        userinfo, host = netloc.rsplit("@", 1)
        username = userinfo.split(":", 1)[0]
        netloc = f"{username}:***@{host}" if username else f"***@{host}"
    masked = urlunsplit((parts.scheme, netloc, parts.path, "***" if parts.query else "", "***" if parts.fragment else ""))
    return _mask_sensitive_text(masked)


def _active_config_paths() -> dict[str, str | None]:
    paths = {
        "role_policy": settings.role_policy_path,
        "source_policy": settings.source_policy_path,
        "chunking_policy": settings.chunking_policy_path,
    }
    return {name: path if path and Path(path).exists() else None for name, path in paths.items()}


def _enabled_features() -> dict[str, bool]:
    return {
        "translation": True,
        "caching": bool(settings.redis_url),
        "metrics": True,
        "rate_limit": settings.rate_limit_per_minute > 0,
    }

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



def _audit_admin_action(redis: RagRedis, action: str, *, destructive: bool = False, **details: Any) -> None:
    entry = {
        "action": action,
        "destructive": destructive,
        "details": details,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        redis.client.lpush(RagRedis.admin_audit_key(), json.dumps(entry, ensure_ascii=False, sort_keys=True))
        redis.client.ltrim(RagRedis.admin_audit_key(), 0, 999)
        redis.client.expire(RagRedis.admin_audit_key(), ADMIN_AUDIT_TTL_SECONDS)
    except Exception:
        pass


def _enqueue_admin_index_job(request: IndexWorkspaceRequest, *, mode: str, redis: RagRedis | None = None) -> dict[str, Any]:
    redis = redis or get_redis()
    job_id = f"idx_{uuid4().hex}"
    now = datetime.now(timezone.utc).isoformat()
    lock_project = request.project_id or "__collection__"
    if not redis.acquire_index_lock(lock_project, job_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Indexing already running for project_id")
    payload = {**request.model_dump(), "mode": mode, "admin": True, "force_recreate": mode != "incremental"}
    job = {"job_id": job_id, **payload, "queued_at": now}
    redis.set_json(
        RagRedis.index_job_key(job_id),
        {"job_id": job_id, **payload, "status": "queued", "queued_at": now, "created_at": now, "updated_at": now},
        INDEX_JOB_TTL_SECONDS,
    )
    redis.enqueue_index_job(job)
    if mode in {"force_project", "force_workspace", "path_subset", "recreate_collection"}:
        _audit_admin_action(redis, f"index_job.{mode}", destructive=True, job_id=job_id, project_id=request.project_id, workspace_id=request.workspace_id, collection=settings.qdrant_collection, path_prefixes=request.path_prefixes)
    return {"job_id": job_id, "status": "queued", "project_id": request.project_id, "workspace_id": request.workspace_id, "mode": mode}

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


def _redis_index_metrics(redis: RagRedis) -> dict[str, Any]:
    metrics = metrics_snapshot()
    try:
        jobs_by_status = {str(_decode(key)): int(value) for key, value in redis.client.hgetall(RagRedis.index_metrics_jobs_by_status_key()).items()}
        metrics["index_jobs_by_status"] = jobs_by_status or metrics.get("index_jobs_by_status", {})
        duration = redis.client.get(RagRedis.index_metrics_duration_key())
        chunks = redis.client.get(RagRedis.index_metrics_chunks_key())
        errors = redis.client.get(RagRedis.index_metrics_errors_key())
        if duration is not None:
            metrics["indexing_duration_ms_sum"] = float(_decode(duration))
        if chunks is not None:
            metrics["chunks_indexed_total"] = int(_decode(chunks))
        if errors is not None:
            metrics["indexing_errors_total"] = int(_decode(errors))
    except Exception:
        pass
    return metrics


def _recent_failed_jobs(redis: RagRedis) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    try:
        for raw_id in redis.client.lrange(RagRedis.recent_failed_jobs_key(), 0, RECENT_JOB_LIMIT - 1):
            job_id = str(_decode(raw_id))
            payload = redis.get_json(RagRedis.index_job_key(job_id)) or redis.get_json(RagRedis.index_job_summary_key(job_id)) or {}
            jobs.append(_normalize_job(RagRedis.index_job_key(job_id), payload, redis.client.ttl(RagRedis.index_job_key(job_id))))
    except Exception:
        return jobs
    return jobs


def _qdrant_count(client: QdrantClient) -> int | None:
    try:
        result = client.count(collection_name=settings.qdrant_collection, exact=False)
        return int(result.count)
    except Exception:
        return None


@router.get("/ready", response_model=AdminReadyResponse)
def ready() -> AdminReadyResponse:
    policy = load_role_policy()
    return AdminReadyResponse(status="ready", roles=sorted(policy.get("roles", {}).keys()))


@admin_router.get("/index-jobs", response_model=AdminIndexJobsResponse)
def list_index_jobs(
    project_id: str | None = Query(default=None),
    workspace_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=INDEX_JOB_LIST_LIMIT, ge=1, le=500),
) -> AdminIndexJobsResponse:
    redis = get_redis()
    return AdminIndexJobsResponse(jobs=_index_jobs(redis, project_id=project_id, workspace_id=workspace_id, status=status, limit=limit))


@admin_router.get("/index-jobs/{job_id}", response_model=AdminIndexJobDetail)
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
        metrics=_redis_index_metrics(redis),
        recent_failed_jobs=_recent_failed_jobs(redis),
    )


@admin_router.get("/integrations", response_model=AdminIntegrationStatus)
def integrations() -> dict[str, Any]:
    redis = get_redis()
    qdrant = _qdrant_client()
    return {
        "api": {"version": settings.app_version},
        "qdrant": {
            "url": _mask_url(settings.qdrant_url),
            "collection": settings.qdrant_collection,
            "status": _qdrant_health(qdrant).get("status", "unknown"),
            "count": _qdrant_count(qdrant),
        },
        "redis": {
            "url": _mask_url(settings.redis_url),
            "status": _redis_health(redis).get("status", "unknown"),
            "queue_length": _queue_length(redis),
        },
        "active_config_paths": _active_config_paths(),
        "enabled_features": _enabled_features(),
    }


@admin_router.post("/inspect-query", response_model=AdminQueryInspectResponse)
def inspect_query(request: AdminQueryInspectRequest) -> dict[str, Any]:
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


@admin_router.post("/index-jobs", response_model=AdminIndexJobSummary)
def create_index_job(request: IndexWorkspaceRequest) -> dict[str, Any]:
    return _enqueue_admin_index_job(request, mode=request.mode)


@admin_router.post("/index-jobs/{job_id}/retry", response_model=AdminIndexJobSummary)
def retry_index_job(job_id: str, request: AdminManualActionRequest | None = None) -> dict[str, Any]:
    redis = get_redis()
    key = RagRedis.index_job_key(job_id)
    payload = redis.get_json(key)
    if not isinstance(payload, dict):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Index job not found")
    new_job_id = f"idx_{uuid4().hex}"
    now = datetime.now(timezone.utc).isoformat()
    retry_payload = {k: v for k, v in payload.items() if k not in {"job_id", "status", "started_at", "finished_at", "duration_ms", "errors", "errors_count"}}
    retry_payload.update({"job_id": new_job_id, "status": "queued", "retry_of": job_id, "queued_at": now, "created_at": now, "updated_at": now})
    redis.set_json(RagRedis.index_job_key(new_job_id), retry_payload, INDEX_JOB_TTL_SECONDS)
    redis.enqueue_index_job({**retry_payload, "status": "queued"})
    _audit_admin_action(redis, "index_job.retry", job_id=job_id, retry_job_id=new_job_id, reason=request.reason if request else None)
    return {"job_id": new_job_id, "status": "queued", "retry_of": job_id}


@admin_router.post("/index-jobs/{job_id}/cancel", response_model=AdminIndexJobSummary)
def cancel_index_job(job_id: str, request: AdminManualActionRequest | None = None) -> dict[str, Any]:
    redis = get_redis()
    key = RagRedis.index_job_key(job_id)
    payload = redis.get_json(key)
    if not isinstance(payload, dict):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Index job not found")
    now = datetime.now(timezone.utc).isoformat()
    payload.update({"status": "cancelled", "cancel_requested": True, "updated_at": now, "finished_at": now})
    redis.set_json(key, payload, INDEX_JOB_TTL_SECONDS)
    _audit_admin_action(redis, "index_job.cancel", destructive=True, job_id=job_id, project_id=payload.get("project_id"), workspace_id=payload.get("workspace_id"), reason=request.reason if request else None)
    return {"job_id": job_id, "status": "cancelled"}


@admin_router.post("/projects/{project_id}/reindex", response_model=AdminIndexJobSummary)
def reindex_project(project_id: str, request: IndexWorkspaceRequest) -> dict[str, Any]:
    request.project_id = project_id
    return _enqueue_admin_index_job(request, mode="force_project")


@admin_router.post("/projects/{project_id}/delete-chunks", response_model=AdminManualActionResponse)
def delete_project_chunks(project_id: str, request: AdminManualActionRequest | None = None) -> dict[str, Any]:
    redis = get_redis()
    client = _qdrant_client()
    client.delete(collection_name=settings.qdrant_collection, points_selector=qm.FilterSelector(filter=qm.Filter(must=[qm.FieldCondition(key="project_id", match=qm.MatchValue(value=project_id))])), wait=True)
    _audit_admin_action(redis, "project.delete_chunks", destructive=True, project_id=project_id, collection=settings.qdrant_collection, reason=request.reason if request else None)
    return {"status": "deleted", "project_id": project_id, "collection": settings.qdrant_collection}


@admin_router.post("/collections/recreate", response_model=AdminManualActionResponse)
def recreate_collection(request: AdminManualActionRequest | None = None) -> dict[str, Any]:
    redis = get_redis()
    client = _qdrant_client()
    try:
        client.delete_collection(collection_name=settings.qdrant_collection)
    except Exception:
        pass
    client.create_collection(collection_name=settings.qdrant_collection, vectors_config=qm.VectorParams(size=VECTOR_SIZE, distance=qm.Distance.COSINE))
    _audit_admin_action(redis, "collection.recreate", destructive=True, collection=settings.qdrant_collection, reason=request.reason if request else None)
    return {"status": "recreated", "collection": settings.qdrant_collection}


@admin_router.post("/reset-index", response_model=AdminManualActionResponse)
def reset_index(request: AdminManualActionRequest | None = None) -> dict[str, Any]:
    return recreate_collection(request)


@admin_router.post("/reindex-workspace", response_model=AdminIndexJobSummary)
def reindex_workspace(request: IndexWorkspaceRequest) -> dict[str, Any]:
    return _enqueue_admin_index_job(request, mode="force_workspace")


@admin_router.get("/logs", response_model=list[AdminLogEntry])
def logs(limit: int = Query(default=100, ge=1, le=1000)) -> list[dict[str, Any]]:
    redis = get_redis()
    entries: list[dict[str, Any]] = []
    try:
        for raw in redis.client.lrange(RagRedis.admin_audit_key(), 0, limit - 1):
            try:
                payload = json.loads(_decode(raw))
            except Exception:
                payload = {"level": "info", "source": "rag-api", "message": str(_decode(raw))}
            if isinstance(payload, dict):
                payload.setdefault("level", "warning" if payload.get("destructive") else "info")
                payload.setdefault("source", "rag-api")
                payload.setdefault("message", payload.get("action"))
                entries.append(payload)
    except Exception:
        return entries
    return entries


router.include_router(admin_router)
