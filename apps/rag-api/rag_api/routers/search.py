import logging
import time
from uuid import uuid4

from fastapi import APIRouter, Depends

from ..auth import require_api_key
from ..context_pack import build_context_pack
from ..metrics import record_cache_event, record_query
from ..redis_client import CONTEXT_PACK_CACHE_TTL_SECONDS, FEEDBACK_TTL_SECONDS, SEARCH_CACHE_TTL_SECONDS, RagRedis, get_redis, stable_hash
from ..reranker import rerank
from ..wiki_recall import recall_compiled_wiki
from ..role_policy import assert_role_allowed, assert_source_types_allowed
from ..schemas import ContextPackRequest, ContextPackResponse, FeedbackRequest, SearchRequest, SearchResponse
from ..translator import detect_language, translate_vi_to_en

router = APIRouter(prefix="/v1/rag", tags=["rag"], dependencies=[Depends(require_api_key)])
audit_logger = logging.getLogger("rag_api.audit")


def _cache_lookup(key: str, cache_name: str) -> dict | None:
    try:
        payload = get_redis().get_json(key)
    except Exception:
        record_cache_event(cache_name, "miss")
        return None
    record_cache_event(cache_name, "hit" if payload is not None else "miss")
    return payload


def _cache_store(key: str, payload: dict, ttl: int) -> None:
    try:
        get_redis().set_json(key, payload, ttl)
    except Exception:
        pass


@router.post("/search", response_model=SearchResponse)
def search(request: SearchRequest) -> dict:
    started = time.perf_counter()
    query_id = f"qry_{uuid4().hex}"
    query_hash = stable_hash(request.query)
    translated = False
    status = "ok"
    result_count = 0
    try:
        policy = assert_role_allowed(request.role, request.top_k)
        assert_source_types_allowed(request.role, request.source_types)
        query_language = detect_language(request.query)
        translated = bool(request.translate_query and query_language == "vi")
        query_en = translate_vi_to_en(request.query)["translated_text"] if translated else request.query
        key = RagRedis.search_key(request.project_id, request.role, stable_hash({"request": request.model_dump(), "query_en": query_en}))
        cached = _cache_lookup(key, "search")
        if cached is not None:
            result_count = len(cached.get("results", []))
            query_id = cached.get("query_id", query_id)
            status = "cached"
            return cached
        recall = recall_compiled_wiki(request, policy, query_text=query_en)
        results = rerank(recall["results"], query_text=query_en, request=request)
        result_count = len(results)
        payload = {"query_id": query_id, "project_id": request.project_id, "role": request.role, "query_original": request.query, "query_en": query_en, "results": results, "workflow": recall["workflow"], "intent": recall["intent"]}
        _cache_store(key, payload, SEARCH_CACHE_TTL_SECONDS)
        return payload
    except Exception:
        status = "error"
        raise
    finally:
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        record_query(status, duration_ms)
        audit_logger.info(
            "query_audit",
            extra={
                "query_id": query_id,
                "project_id": request.project_id,
                "role": request.role,
                "query_hash": query_hash,
                "translated": translated,
                "top_k": request.top_k,
                "result_count": result_count,
                "duration_ms": duration_ms,
                "status": status,
            },
        )


@router.post("/context-pack", response_model=ContextPackResponse)
def context_pack(request: ContextPackRequest) -> dict:
    policy = assert_role_allowed(request.role, request.top_k)
    if request.max_context_tokens > policy.get("max_context_tokens", request.max_context_tokens):
        request.max_context_tokens = policy["max_context_tokens"]
    assert_source_types_allowed(request.role, request.required_source_types)
    query_language = detect_language(request.task)
    task_en = translate_vi_to_en(request.task)["translated_text"] if query_language == "vi" else request.task
    key = RagRedis.context_pack_key(request.project_id, request.role, stable_hash({"request": request.model_dump(), "task_en": task_en}))
    cached = _cache_lookup(key, "context_pack")
    if cached is not None:
        return cached
    recall = recall_compiled_wiki(request, policy, query_text=task_en)
    results = rerank(recall["results"], query_text=task_en, request=request)
    payload = build_context_pack(request, results, task_en, workflow=recall["workflow"], intent=recall["intent"])
    _cache_store(key, payload, CONTEXT_PACK_CACHE_TTL_SECONDS)
    return payload


@router.post("/feedback")
def feedback(request: FeedbackRequest) -> dict:
    feedback_id = request.query_id or request.context_pack_id
    if feedback_id:
        _cache_store(RagRedis.feedback_key(feedback_id), request.model_dump(), FEEDBACK_TTL_SECONDS)
    return {"status": "accepted", "query_id": request.query_id, "context_pack_id": request.context_pack_id}
