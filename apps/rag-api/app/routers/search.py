from fastapi import APIRouter, Depends

from ..auth import require_api_key
from ..context_pack import build_context_pack
from ..reranker import rerank
from ..retriever import search_chunks
from ..role_policy import assert_role_allowed
from ..schemas import ContextPackRequest, SearchRequest
from ..translator import translate_vi_to_en

router = APIRouter(prefix="/v1/rag", tags=["rag"], dependencies=[Depends(require_api_key)])


@router.post("/search")
def search(request: SearchRequest) -> dict:
    policy = assert_role_allowed(request.role, request.top_k)
    query_en = translate_vi_to_en(request.query)["translated_text"] if request.translate_query else request.query
    results = rerank(search_chunks(request, policy))
    return {"query_id": "qry_mvp", "project_id": request.project_id, "role": request.role, "query_original": request.query, "query_en": query_en, "results": results}


@router.post("/context-pack")
def context_pack(request: ContextPackRequest) -> dict:
    policy = assert_role_allowed(request.role, request.top_k)
    task_en = translate_vi_to_en(request.task)["translated_text"]
    results = rerank(search_chunks(request, policy))
    return build_context_pack(request, results, task_en)
