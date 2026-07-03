from abc import ABC, abstractmethod
from typing import Any

from qdrant_client import QdrantClient

from .config import settings
from .embeddings import embed_text
from .role_policy import build_qdrant_filter


class RetrieverProvider(ABC):
    @abstractmethod
    def search_chunks(self, request: Any, policy: dict, query_text: str | None = None) -> list[dict]:
        raise NotImplementedError


class QdrantRetriever(RetrieverProvider):
    def __init__(self) -> None:
        self._client: QdrantClient | None = None

    @property
    def client(self) -> QdrantClient:
        if self._client is None:
            self._client = QdrantClient(url=settings.qdrant_url, timeout=settings.request_timeout_seconds)
        return self._client

    def search_chunks(self, request: Any, policy: dict, query_text: str | None = None) -> list[dict]:
        vector = embed_text(query_text or getattr(request, "query", None) or getattr(request, "task", ""))
        source_types = getattr(request, "source_types", None) or getattr(request, "required_source_types", None) or []
        query_filter = build_qdrant_filter(
            role=request.role,
            project_id=request.project_id,
            workspace_id=request.workspace_id,
            source_types=source_types,
            path_prefixes=getattr(request, "path_prefixes", []),
        )
        try:
            points = self.client.search(
                collection_name=settings.qdrant_collection,
                query_vector=vector,
                query_filter=query_filter,
                limit=request.top_k,
                with_payload=True,
            )
        except Exception:
            # MVP should stay available when Qdrant is not bootstrapped yet; health exposes connectivity.
            return []

        return [self._point_to_result(point, request) for point in points]

    @staticmethod
    def _point_to_result(point: Any, request: Any) -> dict:
        payload = point.payload or {}
        result = {
            "id": str(point.id),
            "path": payload.get("path", ""),
            "chunk_index": payload.get("chunk_index", 0),
            "score": float(point.score or 0),
            "source_type": payload.get("source_type"),
            "metadata": {k: v for k, v in payload.items() if k not in {"text", "original_text", "translated_text"}},
        }
        if getattr(request, "include_original_text", True):
            result["original_text"] = payload.get("original_text")
        if getattr(request, "include_translated_text", True):
            result["translated_text"] = payload.get("translated_text")
        result["text"] = result.get("translated_text") or result.get("original_text") or payload.get("text")
        return result


retriever_provider: RetrieverProvider = QdrantRetriever()


def search_chunks(request: Any, policy: dict, query_text: str | None = None) -> list[dict]:
    return retriever_provider.search_chunks(request, policy, query_text=query_text)
