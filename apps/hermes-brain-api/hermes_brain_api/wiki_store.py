from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import settings
from .metadata_store import create_patch_metadata, get_page_metadata, hash_text, register_source, upsert_page_metadata
from .schemas import WikiPage, WikiPageSummary

_SECRET_PATTERNS = [re.compile(pattern, re.IGNORECASE) for pattern in [r"api[_-]?key\s*=", r"secret\s*=", r"token\s*=", r"-----BEGIN .*PRIVATE KEY-----"]]


def brain_root() -> Path:
    return settings.hermes_brain_path


def _slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower() or "source"


def _parse_page(path: Path) -> WikiPage:
    text = path.read_text(encoding="utf-8")
    frontmatter: dict[str, Any] = {}
    body = text
    if text.startswith("---\n"):
        _, fm, body = text.split("---\n", 2)
        for line in fm.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                frontmatter[key.strip()] = value.strip().strip('"')
    title = frontmatter.get("title") or next((line.lstrip("# ").strip() for line in body.splitlines() if line.startswith("#")), path.stem)
    summary = frontmatter.get("summary") or " ".join(body.split())[:240]
    rel = path.relative_to(brain_root()).as_posix()
    page_id = frontmatter.get("page_id") or frontmatter.get("id") or path.stem
    metadata = get_page_metadata(page_id) or {}
    return WikiPage(
        page_id=page_id,
        path=rel,
        title=metadata.get("title") or title,
        summary=summary,
        confidence=metadata.get("confidence") or (frontmatter.get("confidence", "unknown") if frontmatter.get("confidence", "unknown") in {"low", "medium", "high", "unknown"} else "unknown"),
        last_verified=str(metadata.get("last_verified")) if metadata.get("last_verified") else frontmatter.get("last_verified"),
        status=metadata.get("status") or frontmatter.get("status"),
        frontmatter=frontmatter,
        body=body.strip(),
    )


def list_compiled_pages() -> list[WikiPage]:
    wiki_dir = brain_root() / "wiki"
    if not wiki_dir.exists():
        return []
    return [_parse_page(path) for path in sorted(wiki_dir.rglob("*.md")) if path.is_file()]


def summarize(page: WikiPage) -> WikiPageSummary:
    return WikiPageSummary(**page.model_dump(exclude={"body", "frontmatter", "status"}))


def _normalize_text(value: str | None) -> str:
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value.lower())
    without_marks = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9_-]+", " ", without_marks)


def _tokens(value: str | None) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9_-]+", _normalize_text(value)) if len(token) > 1}


def _field_score(query_tokens: set[str], query_phrase: str, value: str | None, weight: float) -> float:
    normalized_value = _normalize_text(value)
    if not normalized_value:
        return 0.0
    value_tokens = set(re.findall(r"[a-z0-9_-]+", normalized_value))
    token_matches = len(query_tokens & value_tokens)
    substring_matches = sum(1 for token in query_tokens if token in normalized_value and token not in value_tokens)
    phrase_bonus = len(query_phrase) > 2 and query_phrase in normalized_value
    return (token_matches * weight) + (substring_matches * weight * 0.35) + (weight * 2.0 if phrase_bonus else 0.0)


def score_pages(query: str, limit: int, role: str | None = None, project: str | None = None) -> list[WikiPage]:
    query_phrase = _normalize_text(query).strip()
    query_tokens = _tokens(query)
    pages = list_compiled_pages()

    confidence_weights = {"high": 1.35, "medium": 1.15, "unknown": 1.0, "low": 0.85}
    status_weights = {"active": 1.25, "accepted": 1.25, "draft": 0.9, "stale": 0.75}

    def score(page: WikiPage) -> tuple[float, str]:
        lexical_score = (
            _field_score(query_tokens, query_phrase, page.page_id, 6.0)
            + _field_score(query_tokens, query_phrase, page.title, 5.0)
            + _field_score(query_tokens, query_phrase, page.summary, 2.5)
            + _field_score(query_tokens, query_phrase, page.body, 1.0)
        )
        if not lexical_score and not (role or project):
            return (0.0, page.path)

        frontmatter = page.frontmatter
        role_values = " ".join(str(frontmatter.get(key, "")) for key in ("owner", "owner_role", "role", "roles"))
        project_values = " ".join(str(frontmatter.get(key, "")) for key in ("project", "projects"))
        scope_score = 0.0
        if role and _tokens(role) & _tokens(role_values):
            scope_score += 3.0
        if project and _tokens(project) & _tokens(project_values):
            scope_score += 3.0

        confidence_weight = confidence_weights.get(page.confidence, confidence_weights["unknown"])
        status_weight = status_weights.get((page.status or "").lower(), 1.0)
        return ((lexical_score + scope_score) * confidence_weight * status_weight, page.path)

    ranked = sorted(pages, key=score, reverse=True)
    matches = [page for page in ranked if score(page)[0] > 0]
    return matches[:limit] or ranked[:limit]


def get_page(page_id: str) -> WikiPage | None:
    for page in list_compiled_pages():
        if page.page_id == page_id or Path(page.path).stem == page_id:
            return page
    return None


@dataclass
class RawSourceRecord:
    source_id: str
    source_path: str
    source_type: str
    actor_role: str
    compile_mode: str
    sha256: str
    content: str | None
    ingested_at: str


@dataclass
class SourceCompileResult:
    source_id: str
    created_pages: list[str] = field(default_factory=list)
    updated_pages: list[str] = field(default_factory=list)
    lint_warnings: list[str] = field(default_factory=list)
    patch_proposal_ids: list[int] = field(default_factory=list)


def save_raw_source(source_path: str, source_type: str, actor_role: str, compile_mode: str, content: str | None) -> RawSourceRecord:
    payload = content if content is not None else source_path
    if settings.secret_scan_enabled and any(pattern.search(payload) for pattern in _SECRET_PATTERNS):
        raise ValueError("source appears to contain secret material")
    source_id = _slug(source_path)
    digest = hash_text(payload)
    record = RawSourceRecord(
        source_id=source_id,
        source_path=source_path,
        source_type=source_type,
        actor_role=actor_role,
        compile_mode=compile_mode,
        sha256=digest,
        content=content,
        ingested_at=datetime.now(timezone.utc).isoformat(),
    )
    raw_dir = brain_root() / "raw" / "ingested"
    raw_dir.mkdir(parents=True, exist_ok=True)
    with (raw_dir / f"{source_id}.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record.__dict__, ensure_ascii=False) + "\n")
    register_source(source_id, source_path, source_type, digest, actor_role, "ingested")
    return record


def append_raw_source(source_path: str, source_type: str, actor_role: str, compile_mode: str, content: str | None) -> str:
    return save_raw_source(source_path, source_type, actor_role, compile_mode, content).source_id


def _build_source_patch(record: RawSourceRecord) -> str:
    body = record.content or f"Registered source path: {record.source_path}"
    excerpt = body[:1000]
    return (
        f"@@ Proposed compile from raw source {record.source_id} @@\n"
        f"source_path: {record.source_path}\n"
        f"source_type: {record.source_type}\n"
        f"source_sha256: {record.sha256}\n"
        f"compile_mode: {record.compile_mode}\n\n"
        f"{excerpt}"
    )


def create_patch_proposal(page_id: str, actor_role: str, reason: str, patch: str) -> int:
    metadata_proposal_id = create_patch_metadata(page_id, actor_role, reason, patch)
    proposals_dir = brain_root() / "proposals"
    proposals_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted(proposals_dir.glob("*.json"))
    proposal_id = metadata_proposal_id or len(existing) + 1
    record = {"proposal_id": proposal_id, "status": "pending", "page_id": page_id, "actor_role": actor_role, "reason": reason, "patch": patch, "created_at": datetime.now(timezone.utc).isoformat()}
    (proposals_dir / f"{proposal_id:06d}-{_slug(page_id)}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return proposal_id


def sync_page_metadata(page: WikiPage) -> None:
    upsert_page_metadata(page)


def compile_raw_source(record: RawSourceRecord) -> SourceCompileResult:
    result = SourceCompileResult(source_id=record.source_id)
    if record.compile_mode in {"append_only", "raw_only", "none"}:
        result.lint_warnings.append("compile skipped; raw source registered only")
        return result

    page_id = record.source_id
    proposal_id = create_patch_proposal(
        page_id=page_id,
        actor_role=record.actor_role,
        reason=f"Compile raw source {record.source_path} using mode {record.compile_mode}",
        patch=_build_source_patch(record),
    )
    result.patch_proposal_ids.append(proposal_id)
    result.lint_warnings.append(f"compile created pending patch proposal {proposal_id}; wiki pages were not overwritten")
    return result
