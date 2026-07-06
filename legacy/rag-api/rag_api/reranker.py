from abc import ABC, abstractmethod
from typing import Any


class RerankerProvider(ABC):
    @abstractmethod
    def rerank(self, results: list[dict], *, query_text: str | None = None, request: Any | None = None) -> list[dict]:
        raise NotImplementedError


class ScoreExplanationReranker(RerankerProvider):
    """Default deterministic reranker.

    Keeps the interface swappable for a cross-encoder/LLM reranker while adding
    small transparent boosts for exact query mentions in path/text fields.
    """

    def rerank(self, results: list[dict], *, query_text: str | None = None, request: Any | None = None) -> list[dict]:
        query_terms = {term for term in (query_text or "").lower().replace("/", " ").replace("_", " ").split() if len(term) > 1}
        reranked: list[dict] = []
        for result in results:
            explanation = dict(result.get("score_explanation") or {})
            score = float(result.get("score", 0))
            exact_boost = 0.0
            if query_terms:
                path = str(result.get("path") or "").lower()
                text = " ".join(str(result.get(field) or "") for field in ("text", "original_text", "translated_text")).lower()
                path_hits = sum(1 for term in query_terms if term in path)
                text_hits = sum(1 for term in query_terms if term in text)
                exact_boost = min(0.2, path_hits * 0.06 + text_hits * 0.02)
                score += exact_boost
                explanation.update({"reranker": "score_explanation", "exact_match_boost": exact_boost, "path_term_hits": path_hits, "text_term_hits": text_hits})
            else:
                explanation.setdefault("reranker", "score_explanation")
            updated = {**result, "score": score, "score_explanation": explanation}
            reranked.append(updated)
        return sorted(reranked, key=lambda item: item.get("score", 0), reverse=True)


reranker_provider: RerankerProvider = ScoreExplanationReranker()


def rerank(results: list[dict], *, query_text: str | None = None, request: Any | None = None) -> list[dict]:
    return reranker_provider.rerank(results, query_text=query_text, request=request)
