from uuid import uuid4

from fastapi import APIRouter, Depends

from ..auth import require_api_key
from ..context_pack import build_context_pack
from ..reranker import rerank
from ..retriever import search_chunks
from ..role_policy import assert_role_allowed, assert_source_types_allowed
from ..schemas import ContextPackRequest, ContextPackResponse, FeedbackRequest, SearchRequest, SearchResponse
from ..translator import detect_language, translate_vi_to_en

router = APIRouter(prefix="/v1/rag", tags=["rag"], dependencies=[Depends(require_api_key)])


@router.post("/search", response_model=SearchResponse)
def search(request: SearchRequest) -> dict:
    policy = assert_role_allowed(request.role, request.top_k)
    assert_source_types_allowed(request.role, request.source_types)
    query_language = detect_language(request.query)
    query_en = translate_vi_to_en(request.query)["translated_text"] if request.translate_query and query_language == "vi" else request.query
    results = rerank(search_chunks(request, policy, query_text=query_en))
    return {"query_id": f"qry_{uuid4().hex}", "project_id": request.project_id, "role": request.role, "query_original": request.query, "query_en": query_en, "results": results}


@router.post("/context-pack", response_model=ContextPackResponse)
def context_pack(request: ContextPackRequest) -> dict:
    policy = assert_role_allowed(request.role, request.top_k)
    if request.max_context_tokens > policy.get("max_context_tokens", request.max_context_tokens):
        request.max_context_tokens = policy["max_context_tokens"]
    assert_source_types_allowed(request.role, request.required_source_types)
    query_language = detect_language(request.task)
    task_en = translate_vi_to_en(request.task)["translated_text"] if query_language == "vi" else request.task
    results = rerank(search_chunks(request, policy, query_text=task_en))
    return build_context_pack(request, results, task_en)


@router.post("/feedback")
def feedback(request: FeedbackRequest) -> dict:
    # MVP acknowledgement only. Do not log comments; they may contain customer data.
    return {"status": "accepted", "query_id": request.query_id, "context_pack_id": request.context_pack_id}
