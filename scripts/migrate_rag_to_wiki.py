#!/usr/bin/env python3
"""Migrate existing RAG documents/chunks into Hermes Brain wiki pages.

Implements roadmap item "20.5 Convert Existing RAG Docs into Wiki Pages":
- read existing metadata/chunks/docs from Qdrant scroll output, Qdrant itself, JSON, or JSONL
- group by project/module/topic
- write append-only raw source records under hermes-brain/raw/ingested/
- generate compiled Markdown wiki pages under hermes-brain/wiki/
- add standard YAML frontmatter with source_refs back to raw records and document IDs
- mark low-confidence groups as status: draft
- optionally trigger wiki lint and Qdrant wiki-page reindex after migration
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

SUPPORTED_PAGE_TYPES = {
    "overview",
    "architecture",
    "decision",
    "role",
    "module",
    "workflow",
    "runbook",
    "error",
    "lesson",
    "skill",
    "query",
    "glossary",
}
SECRET_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        r"\b(api[_-]?key|access[_-]?token|refresh[_-]?token|password|database_url)\s*=\s*[^\s]+",
        r"\b[A-Za-z0-9_]*SECRET[A-Za-z0-9_]*\s*=\s*[^\s]+",
    )
]


@dataclass
class RagRecord:
    document_id: str
    chunk_id: str
    text: str
    metadata: dict[str, Any]
    raw: dict[str, Any]

    @property
    def path(self) -> str:
        return str(self.metadata.get("path") or self.raw.get("path") or self.document_id or "unknown-source")

    @property
    def project_id(self) -> str:
        return str(self.metadata.get("project_id") or self.raw.get("project_id") or "unknown-project")

    @property
    def module(self) -> str:
        for key in ("module", "component", "service", "package"):
            if self.metadata.get(key):
                return slugify(str(self.metadata[key]))
        parts = [part for part in Path(self.path).parts if part not in {".", ".."}]
        if len(parts) >= 2 and parts[0] in {"apps", "packages", "services"}:
            return slugify(f"{parts[0]}-{parts[1]}")
        if parts:
            return slugify(parts[0])
        return "general"

    @property
    def topic(self) -> str:
        for key in ("topic", "title", "heading", "section"):
            value = self.metadata.get(key) or self.raw.get(key)
            if value:
                return slugify(str(value))
        return slugify(Path(self.path).stem or "general")


@dataclass
class WikiGroup:
    key: tuple[str, str, str]
    records: list[RagRecord] = field(default_factory=list)

    @property
    def project_id(self) -> str:
        return self.key[0]

    @property
    def module(self) -> str:
        return self.key[1]

    @property
    def topic(self) -> str:
        return self.key[2]


def slugify(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower() or "general"


def utc_date() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def stable_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def has_secret(text: str) -> bool:
    return any(pattern.search(text) for pattern in SECRET_PATTERNS)


def load_json_records(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    data = json.loads(text)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("points", "results", "documents", "chunks"):
            if isinstance(data.get(key), list):
                return data[key]
        return [data]
    raise ValueError(f"unsupported JSON structure in {path}")


def qdrant_scroll(url: str, collection: str, limit: int) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    offset: Any = None
    while True:
        body: dict[str, Any] = {"limit": limit, "with_payload": True, "with_vector": False}
        if offset is not None:
            body["offset"] = offset
        request = urllib.request.Request(
            f"{url.rstrip('/')}/collections/{collection}/points/scroll",
            data=json.dumps(body).encode("utf-8"),
            headers={"content-type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=30) as response:  # nosec B310: operator-supplied Qdrant URL
            payload = json.loads(response.read().decode("utf-8"))
        result = payload.get("result", {})
        batch = result.get("points") or []
        records.extend(batch)
        offset = result.get("next_page_offset")
        if not offset or not batch:
            return records


def normalize_record(raw: dict[str, Any]) -> RagRecord | None:
    payload = raw.get("payload") if isinstance(raw.get("payload"), dict) else raw
    metadata = dict(payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {})
    for key, value in payload.items():
        if key not in {"text", "original_text", "translated_text", "metadata", "payload", "vector"}:
            metadata.setdefault(key, value)
    text = str(payload.get("original_text") or payload.get("text") or payload.get("translated_text") or raw.get("text") or "").strip()
    if not text or has_secret(text):
        return None
    document_id = str(metadata.get("document_id") or metadata.get("doc_id") or metadata.get("page_id") or metadata.get("path") or raw.get("id") or stable_hash(text)[:16])
    chunk_id = str(metadata.get("chunk_id") or raw.get("id") or stable_hash(f"{document_id}:{text}")[:16])
    return RagRecord(document_id=document_id, chunk_id=chunk_id, text=text, metadata=metadata, raw=raw)


def group_records(records: Iterable[RagRecord]) -> list[WikiGroup]:
    grouped: dict[tuple[str, str, str], WikiGroup] = {}
    for record in records:
        key = (slugify(record.project_id), record.module, record.topic)
        grouped.setdefault(key, WikiGroup(key)).records.append(record)
    return sorted(grouped.values(), key=lambda group: group.key)


def append_raw_records(brain_root: Path, group: WikiGroup) -> list[str]:
    raw_dir = brain_root / "raw" / "ingested" / "rag-migration"
    raw_dir.mkdir(parents=True, exist_ok=True)
    source_refs: list[str] = []
    raw_path = raw_dir / f"{group.project_id}-{group.module}-{group.topic}.jsonl"
    with raw_path.open("a", encoding="utf-8") as handle:
        for record in group.records:
            payload = {
                "source_id": record.chunk_id,
                "document_id": record.document_id,
                "source_path": record.path,
                "source_type": record.metadata.get("source_type") or record.metadata.get("type") or "rag_chunk",
                "sha256": stable_hash(record.text),
                "metadata": record.metadata,
                "content": record.text,
                "ingested_at": datetime.now(timezone.utc).isoformat(),
                "migration": "20.5 Convert Existing RAG Docs into Wiki Pages",
            }
            handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    source_refs.append(raw_path.relative_to(brain_root).as_posix())
    for record in group.records:
        source_refs.append(f"document:{record.document_id}")
        if record.path and record.path != "unknown-source":
            source_refs.append(record.path)
    return dedupe(source_refs)


def dedupe(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


def infer_page_type(group: WikiGroup) -> str:
    values = " ".join(str(record.metadata.get(key, "")) for record in group.records for key in ("source_type", "type", "path"))
    lowered = values.lower()
    for candidate in ("architecture", "decision", "runbook", "workflow", "role", "glossary", "lesson", "error", "skill", "query", "overview"):
        if candidate in lowered and candidate in SUPPORTED_PAGE_TYPES:
            return candidate
    return "module"


def confidence_and_status(group: WikiGroup) -> tuple[str, str]:
    confidences = [str(record.metadata.get("confidence", "")).lower() for record in group.records]
    if any(value == "high" for value in confidences) and len(group.records) >= 2:
        return "high", "active"
    if group.records and all(record.path != "unknown-source" for record in group.records):
        return "medium", "active"
    return "low", "draft"


def title_for(group: WikiGroup) -> str:
    topic = group.topic.replace("-", " ").title()
    module = group.module.replace("-", " ").title()
    return f"{module}: {topic}"


def render_page(group: WikiGroup, source_refs: list[str]) -> str:
    today = utc_date()
    page_type = infer_page_type(group)
    confidence, status = confidence_and_status(group)
    page_id = f"rag-{group.project_id}-{group.module}-{group.topic}"
    records_sorted = sorted(group.records, key=lambda record: (record.path, record.chunk_id))
    refs_yaml = "\n".join(f"  - {json.dumps(ref, ensure_ascii=False)}" for ref in source_refs)
    body_chunks = []
    for idx, record in enumerate(records_sorted, start=1):
        heading = record.metadata.get("heading") or record.metadata.get("section") or f"Chunk {idx}"
        body_chunks.append(
            f"### {heading}\n\n"
            f"- Source path: `{record.path}`\n"
            f"- Document ID: `{record.document_id}`\n"
            f"- Chunk ID: `{record.chunk_id}`\n\n"
            f"> {record.text.replace(chr(10), chr(10) + '> ')}"
        )
    return (
        "---\n"
        f"id: {page_id}\n"
        f"title: {json.dumps(title_for(group), ensure_ascii=False)}\n"
        f"type: {page_type}\n"
        f"status: {status}\n"
        "owner: technical-lead\n"
        "source_refs:\n"
        f"{refs_yaml}\n"
        "related_pages: []\n"
        f"confidence: {confidence}\n"
        f"created_at: {today}\n"
        f"updated_at: {today}\n"
        f"last_verified: {today}\n"
        "---\n\n"
        f"# {title_for(group)}\n\n"
        "## Summary\n\n"
        f"Migrated from existing RAG records for project `{group.project_id}`, module `{group.module}`, topic `{group.topic}`. "
        f"This page compiles {len(group.records)} source chunk(s).\n\n"
        "## Source References\n\n"
        + "\n".join(f"- `{ref}`" for ref in source_refs)
        + "\n\n## Migrated Content\n\n"
        + "\n\n".join(body_chunks)
        + "\n\n## Verification Notes\n\n"
        + ("- Source-backed enough for active use.\n" if status != "draft" else "- Marked draft because source confidence or source identity is incomplete.\n")
    )


def write_wiki_pages(brain_root: Path, groups: Iterable[WikiGroup], dry_run: bool) -> list[Path]:
    written: list[Path] = []
    wiki_dir = brain_root / "wiki" / "modules"
    wiki_dir.mkdir(parents=True, exist_ok=True)
    for group in groups:
        source_refs = append_raw_records(brain_root, group) if not dry_run else [f"document:{record.document_id}" for record in group.records]
        page_path = wiki_dir / f"rag-{group.project_id}-{group.module}-{group.topic}.md"
        if page_path.exists():
            page_path = wiki_dir / f"rag-{group.project_id}-{group.module}-{group.topic}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.md"
        if not dry_run:
            page_path.write_text(render_page(group, source_refs), encoding="utf-8")
        written.append(page_path)
    return written


def post_json(url: str, payload: dict[str, Any], headers: dict[str, str] | None = None) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"content-type": "application/json", **(headers or {})},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # nosec B310: operator-supplied service URL
        return json.loads(response.read().decode("utf-8"))


def trigger_lint(args: argparse.Namespace) -> None:
    if not args.lint_url:
        return
    print(json.dumps({"wiki_lint": post_json(args.lint_url, {})}, ensure_ascii=False))


def trigger_reindex(args: argparse.Namespace) -> None:
    if not args.reindex_url:
        return
    headers = {"Authorization": f"Bearer {args.rag_api_key}"} if args.rag_api_key else {}
    payload = {"project_id": args.project_id, "workspace_id": args.workspace_id, "workspace_path": args.workspace_path}
    print(json.dumps({"wiki_reindex": post_json(args.reindex_url, payload, headers=headers)}, ensure_ascii=False))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Migrate existing RAG docs/chunks into Hermes Brain wiki pages.")
    parser.add_argument("--input", type=Path, action="append", help="JSON/JSONL Qdrant scroll export or chunk metadata file. May be repeated.")
    parser.add_argument("--qdrant-url", default=os.getenv("QDRANT_URL") or os.getenv("RAG_QDRANT_URL"), help="Qdrant URL to scroll when --input is omitted.")
    parser.add_argument("--collection", default=os.getenv("RAG_QDRANT_COLLECTION") or os.getenv("QDRANT_COLLECTION") or "hermes_rag_chunks")
    parser.add_argument("--brain-root", type=Path, default=Path("hermes-brain"))
    parser.add_argument("--project-id", default=os.getenv("PROJECT_ID", "claw3d-hermes"))
    parser.add_argument("--workspace-id", default=os.getenv("WORKSPACE_ID", "main-workspace"))
    parser.add_argument("--workspace-path", default=os.getenv("WORKSPACE_PATH", "/workspace"))
    parser.add_argument("--scroll-limit", type=int, default=256)
    parser.add_argument("--lint-url", default=os.getenv("WIKI_LINT_URL"), help="Optional lint endpoint, e.g. http://localhost:9716/wiki/lint")
    parser.add_argument("--reindex-url", default=os.getenv("RAG_REINDEX_URL"), help="Optional reindex endpoint, e.g. http://localhost:9715/v1/index/workspace")
    parser.add_argument("--rag-api-key", default=os.getenv("RAG_API_KEY"))
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    raw_records: list[dict[str, Any]] = []
    if args.input:
        for path in args.input:
            raw_records.extend(load_json_records(path))
    elif args.qdrant_url:
        raw_records.extend(qdrant_scroll(args.qdrant_url, args.collection, args.scroll_limit))
    else:
        print("Provide --input or --qdrant-url/QDRANT_URL", file=sys.stderr)
        return 2

    records = [record for raw in raw_records if (record := normalize_record(raw)) is not None]
    groups = group_records(records)
    written = write_wiki_pages(args.brain_root, groups, args.dry_run)
    if not args.dry_run:
        trigger_lint(args)
        trigger_reindex(args)
    print(json.dumps({"records_read": len(raw_records), "records_migrated": len(records), "pages_written": [str(path) for path in written]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
