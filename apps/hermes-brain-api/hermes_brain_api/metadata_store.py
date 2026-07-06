from __future__ import annotations

import hashlib
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import settings
from .schemas import WikiPage

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "sql" / "001_wiki_metadata.sql"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@contextmanager
def connect() -> Iterator[Any]:
    if not settings.database_url:
        yield None
        return
    try:
        import psycopg
    except ImportError as exc:  # pragma: no cover - exercised only in misconfigured runtime
        raise RuntimeError("psycopg is required when HERMES_BRAIN_API_DATABASE_URL is set") from exc
    with psycopg.connect(settings.database_url) as conn:
        yield conn


def init_schema() -> None:
    with connect() as conn:
        if conn is None:
            return
        conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.commit()


def metadata_enabled() -> bool:
    return bool(settings.database_url)


def upsert_page_metadata(page: WikiPage) -> None:
    with connect() as conn:
        if conn is None:
            return
        fm = page.frontmatter
        conn.execute(
            """
            INSERT INTO wiki_pages (id, path, type, title, status, owner_role, confidence, last_verified, content_hash, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NULLIF(%s, '')::timestamptz, %s, now())
            ON CONFLICT (id) DO UPDATE SET
              path = EXCLUDED.path,
              type = EXCLUDED.type,
              title = EXCLUDED.title,
              status = EXCLUDED.status,
              owner_role = EXCLUDED.owner_role,
              confidence = EXCLUDED.confidence,
              last_verified = EXCLUDED.last_verified,
              content_hash = EXCLUDED.content_hash,
              updated_at = now()
            """,
            (
                page.page_id,
                page.path,
                (fm.get("type") or page.path.split("/")[1]) if page.path.startswith("wiki/") and len(page.path.split("/")) > 1 else (fm.get("type") or "page"),
                page.title,
                page.status or fm.get("status") or "active",
                fm.get("owner_role") or fm.get("owner"),
                page.confidence,
                page.last_verified or "",
                hash_text(page.body),
            ),
        )
        conn.commit()


def get_page_metadata(page_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        if conn is None:
            return None
        row = conn.execute(
            "SELECT id, path, type, title, status, owner_role, confidence, last_verified, content_hash, updated_at FROM wiki_pages WHERE id = %s",
            (page_id,),
        ).fetchone()
        if not row:
            return None
        keys = ["id", "path", "type", "title", "status", "owner_role", "confidence", "last_verified", "content_hash", "updated_at"]
        return dict(zip(keys, row, strict=True))


def register_source(source_id: str, source_path: str, source_type: str, source_hash: str, actor_role: str, status: str = "ingested") -> None:
    with connect() as conn:
        if conn is None:
            return
        conn.execute(
            """
            INSERT INTO wiki_sources (id, source_type, source_path, source_hash, status, ingested_at)
            VALUES (%s, %s, %s, %s, %s, now())
            ON CONFLICT (id) DO UPDATE SET source_hash = EXCLUDED.source_hash, status = EXCLUDED.status, ingested_at = now()
            """,
            (source_id, source_type, source_path, source_hash, status),
        )
        audit_event(conn, actor_role, "source.ingest", source_id=source_id, summary=f"Ingested {source_path}")
        conn.commit()


def create_patch_metadata(page_id: str, actor_role: str, reason: str, patch: str) -> int | None:
    with connect() as conn:
        if conn is None:
            return None
        row = conn.execute(
            "INSERT INTO wiki_patch_proposals (page_id, actor_role, patch, reason) VALUES (%s, %s, %s, %s) RETURNING id",
            (page_id, actor_role, patch, reason),
        ).fetchone()
        proposal_id = int(row[0])
        audit_event(conn, actor_role, "patch.propose", page_id=page_id, summary=reason)
        conn.commit()
        return proposal_id


def record_verification(
    actor_role: str,
    claim: str,
    verdict: str,
    confidence: str,
    page_id: str | None = None,
    source_id: str | None = None,
    evidence_path: str | None = None,
    evidence_hash: str | None = None,
) -> None:
    with connect() as conn:
        if conn is None:
            return
        conn.execute(
            """
            INSERT INTO wiki_verification_records (page_id, source_id, actor_role, claim, verdict, confidence, evidence_path, evidence_hash)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (page_id, source_id, actor_role, claim, verdict, confidence, evidence_path, evidence_hash),
        )
        audit_event(conn, actor_role, "claim.verify", page_id=page_id, source_id=source_id, summary=verdict)
        conn.commit()


def audit_event(conn: Any, actor_role: str, action: str, page_id: str | None = None, source_id: str | None = None, summary: str | None = None) -> None:
    conn.execute(
        "INSERT INTO wiki_audit_events (actor_role, action, page_id, source_id, summary) VALUES (%s, %s, %s, %s, %s)",
        (actor_role, action, page_id, source_id, summary),
    )
