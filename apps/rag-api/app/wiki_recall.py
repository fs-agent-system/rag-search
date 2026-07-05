from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import _REPO_ROOT
from .retriever import expand_query, search_pages, _path_boost, _tokenize

WIKI_ROOT = _REPO_ROOT / "hermes-brain"
COMPILED_WIKI_DIR = WIKI_ROOT / "wiki"
INDEX_PATH = WIKI_ROOT / "index.md"
STALE_OR_LOW_CONFIDENCE = {"low", "draft", "stale", "unknown", ""}


@dataclass(frozen=True)
class WikiPage:
    path: str
    page_type: str
    metadata: dict[str, Any]
    title: str
    summary: str
    body: str


def recall_compiled_wiki(request: Any, policy: dict, query_text: str | None = None, *, allow_secondary_semantic: bool = True) -> dict[str, Any]:
    """Wiki-first recall for the normal query path.

    The compiled wiki is the source of truth. Qdrant/raw chunk retrieval is deliberately
    not called here; semantic search is limited to summaries/sections parsed from
    hermes-brain/wiki/**/*.md.
    """
    query = query_text or getattr(request, "query", None) or getattr(request, "task", "")
    max_pages = int(getattr(request, "top_k", 8))
    pages = _load_wiki_pages()
    intent = classify_query(query, pages)
    primary = _score_pages(query, pages, mode="page")
    selected = [item for item in primary if item[0] > 0][:max_pages]
    semantic_used = False
    secondary_channel = None
    if allow_secondary_semantic and _needs_secondary_recall(selected):
        secondary = _score_pages(query, pages, mode="section")
        selected = _merge_scored_pages(selected, secondary)[:max_pages]
        semantic_used = True
        secondary_channel = "local_wiki_sections"
    results = [_page_to_result(page, score, query, intent, semantic_used) for score, page in selected]
    if allow_secondary_semantic and _needs_qdrant_secondary(results):
        qdrant_results = search_pages(request, policy, query_text=query)
        if qdrant_results:
            results = _merge_result_dicts(results, qdrant_results)[:max_pages]
            semantic_used = True
            secondary_channel = "qdrant_wiki_page_sections"
    return {
        "intent": intent,
        "results": results,
        "workflow": {
            "source_of_truth": "compiled_wiki",
            "wiki_root": _display_path(COMPILED_WIKI_DIR),
            "read_index_first": INDEX_PATH.exists(),
            "secondary_semantic_search": semantic_used,
            "secondary_channel": secondary_channel,
            "qdrant_usage": "only_when_direct_wiki_lookup_is_insufficient",
            "raw_chunks_allowed_for": ["verify", "recompile_wiki"],
            "write_back": _proposed_write_back(query, results),
        },
    }


def classify_query(query: str, pages: list[WikiPage]) -> dict[str, Any]:
    tokens = set(_tokenize(expand_query(query)))
    type_scores: dict[str, int] = {}
    project_scores: dict[str, int] = {}
    domain_scores: dict[str, int] = {}
    for page in pages:
        text = " ".join([page.path, page.title, page.summary, " ".join(map(str, page.metadata.get("tags", [])))])
        page_tokens = set(_tokenize(text))
        overlap = len(tokens & page_tokens)
        if overlap <= 0:
            continue
        type_scores[page.page_type] = type_scores.get(page.page_type, 0) + overlap
        project = str(page.metadata.get("project") or "").strip()
        if project:
            project_scores[project] = project_scores.get(project, 0) + overlap
        domain = page.path.split("/", 2)[1] if page.path.startswith("wiki/") and len(page.path.split("/")) > 1 else page.page_type
        domain_scores[domain] = domain_scores.get(domain, 0) + overlap
    return {
        "project": _best(project_scores),
        "domain": _best(domain_scores),
        "page_type": _best(type_scores),
    }


def _load_wiki_pages() -> list[WikiPage]:
    if not COMPILED_WIKI_DIR.exists():
        return []
    pages: list[WikiPage] = []
    for path in sorted(COMPILED_WIKI_DIR.rglob("*.md")):
        raw = path.read_text(encoding="utf-8")
        metadata, body = _split_frontmatter(raw)
        rel = path.relative_to(WIKI_ROOT).as_posix()
        page_type = str(metadata.get("type") or (rel.split("/", 2)[1] if rel.startswith("wiki/") else "wiki"))
        title = _first_heading(body) or path.stem.replace("-", " ").title()
        pages.append(WikiPage(rel, page_type, metadata, title, _summary(body), body))
    return pages


def _split_frontmatter(raw: str) -> tuple[dict[str, Any], str]:
    if not raw.startswith("---\n"):
        return {}, raw
    end = raw.find("\n---", 4)
    if end == -1:
        return {}, raw
    meta: dict[str, Any] = {}
    for line in raw[4:end].splitlines():
        if ":" in line and not line.startswith(" "):
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip().strip('"')
    return meta, raw[end + 4 :].lstrip()


def _score_pages(query: str, pages: list[WikiPage], *, mode: str) -> list[tuple[float, WikiPage]]:
    expanded = expand_query(query)
    terms = set(_tokenize(expanded))
    scored = []
    for page in pages:
        haystack = page.body if mode == "page" else "\n".join([page.title, page.summary, _section_headings(page.body)])
        page_terms = set(_tokenize(" ".join([page.path, haystack])))
        overlap = len(terms & page_terms)
        phrase_bonus = 0.4 if query.lower() in haystack.lower() else 0
        path_boost, _ = _path_boost(query, expanded, page.path)
        score = overlap / max(len(terms), 1) + phrase_bonus + path_boost
        scored.append((score, page))
    return sorted(scored, key=lambda item: item[0], reverse=True)


def _needs_secondary_recall(selected: list[tuple[float, WikiPage]]) -> bool:
    if len(selected) < 2:
        return True
    return any(str(page.metadata.get("confidence", "unknown")).lower() in STALE_OR_LOW_CONFIDENCE or str(page.metadata.get("status", "")).lower() in STALE_OR_LOW_CONFIDENCE for _, page in selected[:2])


def _merge_scored_pages(primary: list[tuple[float, WikiPage]], secondary: list[tuple[float, WikiPage]]) -> list[tuple[float, WikiPage]]:
    merged = {page.path: (score, page) for score, page in primary}
    for score, page in secondary:
        if score <= 0:
            continue
        current = merged.get(page.path)
        merged[page.path] = (max(score, current[0] if current else 0) + (0.05 if current else 0), page)
    return sorted(merged.values(), key=lambda item: item[0], reverse=True)


def _page_to_result(page: WikiPage, score: float, query: str, intent: dict[str, Any], semantic_used: bool) -> dict[str, Any]:
    confidence = str(page.metadata.get("confidence", "unknown")).lower()
    status = str(page.metadata.get("status", "unknown")).lower()
    needs_verification = confidence in STALE_OR_LOW_CONFIDENCE or status in STALE_OR_LOW_CONFIDENCE
    return {
        "id": page.path,
        "path": page.path,
        "chunk_index": 0,
        "score": float(score),
        "source_type": "compiled_wiki_page",
        "security_level": page.metadata.get("security_level"),
        "metadata": {"title": page.title, "page_type": page.page_type, "confidence": confidence, "status": status, "last_verified": page.metadata.get("last_verified"), "intent": intent, "needs_verification": needs_verification},
        "score_explanation": {"retrieval_channel": "wiki-first" + ("+wiki-summary-semantic" if semantic_used else ""), "source_of_truth": "compiled_wiki", "raw_chunk_use": "verify_or_recompile_only"},
        "text": page.body,
        "original_text": page.body,
        "translated_text": None,
    }



def _needs_qdrant_secondary(results: list[dict]) -> bool:
    if not results:
        return True
    confident = [result for result in results[:2] if not (result.get("metadata") or {}).get("needs_verification")]
    return len(confident) < 2 or max(float(result.get("score") or 0) for result in results[:2]) < 0.35


def _merge_result_dicts(primary: list[dict], secondary: list[dict]) -> list[dict]:
    merged = {str((item.get("metadata") or {}).get("page_id") or item.get("path")): item for item in primary}
    for item in secondary:
        key = str((item.get("metadata") or {}).get("page_id") or item.get("path"))
        current = merged.get(key)
        if current is None or float(item.get("score") or 0) > float(current.get("score") or 0):
            merged[key] = item
    return sorted(merged.values(), key=lambda item: float(item.get("score") or 0), reverse=True)

def _proposed_write_back(query: str, results: list[dict]) -> dict[str, Any] | None:
    if results:
        return None
    slug = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")[:80] or "new-query"
    return {"action": "wiki_propose_patch", "reason": "No compiled wiki page answered this query", "suggested_path": f"wiki/queries/{slug}.md"}


def _first_heading(body: str) -> str | None:
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return None


def _summary(body: str) -> str:
    text = re.sub(r"\s+", " ", re.sub(r"^---.*?---", "", body, flags=re.S)).strip()
    return text[:600]


def _section_headings(body: str) -> str:
    return "\n".join(line.lstrip("# ").strip() for line in body.splitlines() if line.startswith("#"))


def _best(scores: dict[str, int]) -> str | None:
    return max(scores.items(), key=lambda item: item[1])[0] if scores else None


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(_REPO_ROOT))
    except ValueError:
        return str(path)
