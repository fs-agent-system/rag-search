from abc import ABC, abstractmethod
import re
from typing import Any

from qdrant_client import QdrantClient

from .config import settings
from .embeddings import embed_text
from .role_policy import build_qdrant_filter


_QUERY_EXPANSIONS: dict[str, tuple[str, ...]] = {
    "config": ("configuration", "setting", "settings", "env", "environment", "yaml", "yml"),
    "cấu hình": ("config", "configuration", "setting", "settings", "env"),
    "triển khai": ("deploy", "deployment", "docker", "compose", "nginx"),
    "giao diện": ("frontend", "ui", "component", "page", "route", "design"),
    "kiểm thử": ("test", "qa", "bug", "acceptance"),
    "yêu cầu": ("requirement", "client", "roadmap", "account"),
    "database": ("db", "sql", "postgres", "redis", "qdrant"),
    "api": ("controller", "service", "endpoint", "backend"),
}

_PATH_BOOST_RULES: tuple[tuple[tuple[str, ...], tuple[str, ...], str, float], ...] = (
    (("docker", "compose", "nginx", "deploy", "deployment", "config", "configuration", "env"), ("docker", "compose", "nginx", "deploy", "deployment", "config"), "devops config", 0.22),
    (("api", "controller", "service", "database", "backend", "db", "endpoint"), ("api", "controller", "service", "database", "backend", "db"), "backend", 0.18),
    (("component", "page", "route", "ui", "frontend", "design", "giao diện"), ("component", "page", "route", "ui", "frontend", "design"), "frontend/design", 0.18),
    (("test", "bug", "acceptance", "qa", "kiểm thử"), ("test", "bug", "acceptance", "qa"), "QA docs", 0.16),
    (("client", "requirement", "roadmap", "account", "yêu cầu"), ("client", "requirement", "roadmap", "account"), "account-manager docs", 0.16),
)


class RetrieverProvider(ABC):
    @abstractmethod
    def search_pages(self, request: Any, policy: dict, query_text: str | None = None) -> list[dict]:
        raise NotImplementedError


class QdrantRetriever(RetrieverProvider):
    def __init__(self) -> None:
        self._client: QdrantClient | None = None

    @property
    def client(self) -> QdrantClient:
        if self._client is None:
            self._client = QdrantClient(url=settings.qdrant_url, timeout=settings.request_timeout_seconds)
        return self._client

    def search_pages(self, request: Any, policy: dict, query_text: str | None = None) -> list[dict]:
        query = query_text or getattr(request, "query", None) or getattr(request, "task", "")
        expanded_query = expand_query(query)
        vector = embed_text(expanded_query)
        source_types = getattr(request, "source_types", None) or getattr(request, "required_source_types", None) or []
        query_filter = build_qdrant_filter(
            role=request.role,
            project_id=request.project_id,
            workspace_id=request.workspace_id,
            source_types=source_types,
            path_prefixes=getattr(request, "path_prefixes", []),
            policy=policy,
        )
        try:
            dense_points = self.client.search(
                collection_name=settings.qdrant_collection,
                query_vector=vector,
                query_filter=query_filter,
                limit=max(request.top_k * 2, request.top_k),
                with_payload=True,
            )
            dense_results = [self._point_to_result(point, request, "dense", query, expanded_query) for point in dense_points]
            sparse_results = self._keyword_search(request, query_filter, query, expanded_query)
        except Exception:
            # MVP should stay available when Qdrant is not bootstrapped yet; health exposes connectivity.
            return []

        return _deduplicate_pages(_merge_results(dense_results, sparse_results))[: request.top_k]

    def _keyword_search(self, request: Any, query_filter: Any, query: str, expanded_query: str) -> list[dict]:
        try:
            points, _ = self.client.scroll(
                collection_name=settings.qdrant_collection,
                scroll_filter=query_filter,
                limit=max(request.top_k * 8, 64),
                with_payload=True,
                with_vectors=False,
            )
        except Exception:
            return []
        results: list[dict] = []
        terms = _tokenize(expanded_query)
        for point in points:
            result = self._point_to_result(point, request, "keyword", query, expanded_query)
            haystack = " ".join(str(result.get(field) or "") for field in ("path", "text", "original_text", "translated_text")).lower()
            matches = sum(1 for term in terms if term in haystack)
            if matches:
                result["score"] = min(1.0, 0.35 + matches / max(len(terms), 1))
                result["score_explanation"]["keyword_matches"] = matches
                results.append(result)
        return results

    @staticmethod
    def _point_to_result(point: Any, request: Any, channel: str, query: str, expanded_query: str) -> dict:
        payload = point.payload or {}
        base_score = float(getattr(point, "score", 0) or 0)
        path = payload.get("path", "")
        boost, labels = _path_boost(query, expanded_query, path)
        result = {
            "id": str(payload.get("page_id") or point.id),
            "path": path,
            "chunk_index": 0,
            "score": base_score + boost,
            "source_type": payload.get("source_type") or "compiled_wiki_page",
            "security_level": payload.get("security_level"),
            "metadata": {k: v for k, v in payload.items() if k not in {"text", "original_text", "translated_text", "chunk_text_original", "chunk_text_en"}},
            "score_explanation": {"base_score": base_score, "retrieval_channel": channel, "path_boost": boost, "path_boost_labels": labels, "expanded_query": expanded_query, "source_of_truth": "compiled_wiki", "primary_unit": "wiki_page_section"},
        }
        if getattr(request, "include_original_text", True):
            result["original_text"] = payload.get("original_text")
        if getattr(request, "include_translated_text", True):
            result["translated_text"] = payload.get("translated_text")
        result["text"] = result.get("translated_text") or result.get("original_text") or payload.get("text")
        return result


retriever_provider: RetrieverProvider = QdrantRetriever()


def search_pages(request: Any, policy: dict, query_text: str | None = None) -> list[dict]:
    return retriever_provider.search_pages(request, policy, query_text=query_text)


def search_chunks(request: Any, policy: dict, query_text: str | None = None) -> list[dict]:
    # Backward-compatible API name; Qdrant now stores compiled wiki page summaries/sections, not raw chunks.
    return search_pages(request, policy, query_text=query_text)


def expand_query(query: str) -> str:
    normalized = query.lower()
    additions: list[str] = []
    for trigger, synonyms in _QUERY_EXPANSIONS.items():
        if trigger in normalized or any(token in normalized for token in synonyms):
            additions.extend(synonyms)
    unique = list(dict.fromkeys([query, *additions]))
    return " ".join(unique)


def _merge_results(*groups: list[dict]) -> list[dict]:
    merged: dict[str, dict] = {}
    for group in groups:
        for result in group:
            metadata = result.get("metadata") or {}
            key = str(metadata.get("page_id") or metadata.get("chunk_id") or f"{result.get('path', '')}:{metadata.get('section', result.get('chunk_index', 0))}")
            current = merged.get(key)
            if current is None or result.get("score", 0) > current.get("score", 0):
                if current:
                    channels = {current.get("score_explanation", {}).get("retrieval_channel"), result.get("score_explanation", {}).get("retrieval_channel")}
                    result["score_explanation"]["retrieval_channel"] = "+".join(sorted(ch for ch in channels if ch))
                    result["score"] += 0.08
                    result["score_explanation"]["hybrid_overlap_boost"] = 0.08
                merged[key] = result
    return sorted(merged.values(), key=lambda item: item.get("score", 0), reverse=True)


def _deduplicate_pages(results: list[dict]) -> list[dict]:
    seen: set[str] = set()
    deduped: list[dict] = []
    for result in results:
        metadata = result.get("metadata") or {}
        key = str((metadata.get("page_id") or result.get("path", ""), metadata.get("section") or metadata.get("content_hash") or metadata.get("chunk_id") or result.get("chunk_index", 0)))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(result)
    return deduped


def _deduplicate_chunks(results: list[dict]) -> list[dict]:
    return _deduplicate_pages(results)


def _path_boost(query: str, expanded_query: str, path: str) -> tuple[float, list[str]]:
    query_terms = set(_tokenize(expanded_query or query))
    path_lower = path.lower()
    boost = 0.0
    labels: list[str] = []
    for query_markers, path_markers, label, amount in _PATH_BOOST_RULES:
        if query_terms.intersection(query_markers) and any(marker in path_lower for marker in path_markers):
            boost += amount
            labels.append(label)
    return boost, labels


def _tokenize(text: str) -> list[str]:
    return [token for token in re.split(r"[^\w.-]+", text.lower()) if len(token) > 1]
