from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any
import uuid

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm
from redis import Redis

from .chunker import chunk_file
from .scanner import scan_workspace_with_metadata
from .secret_scanner import scan_secrets
from .source_policy import SourcePolicy

_API_APP_PATH = Path(__file__).resolve().parents[3] / "apps" / "rag-api"
if _API_APP_PATH.exists():
    sys.path.insert(0, str(_API_APP_PATH))
from app.metrics import record_index_job
from app.redis_client import RagRedis
from app.translator import translate_vi_to_en

COLLECTION = os.getenv("RAG_QDRANT_COLLECTION", os.getenv("QDRANT_COLLECTION", "hermes_rag_chunks"))
VECTOR_SIZE = 384


def process_job(job: dict[str, Any], *, redis_client: Redis | None = None, qdrant_client: QdrantClient | None = None) -> dict[str, Any]:
    project_id = str(job["project_id"])
    workspace_id = str(job.get("workspace_id") or os.getenv("RAG_WORKSPACE_ID", "main-workspace"))
    workspace = Path(job.get("workspace_path") or job.get("workspace") or os.getenv("RAG_WORKSPACE_PATH", "/workspace"))
    job_id = str(job.get("job_id") or "manual")
    lock_owner = f"{job_id}:{os.getpid()}"
    redis_client = redis_client or Redis.from_url(os.getenv("RAG_REDIS_URL", os.getenv("REDIS_URL", "redis://redis:6379/0")))
    rag_redis = RagRedis(redis_client)

    existing_owner = redis_client.get(RagRedis.index_lock_key(project_id))
    if isinstance(existing_owner, bytes):
        existing_owner = existing_owner.decode("utf-8")
    if existing_owner == job_id:
        redis_client.set(RagRedis.index_lock_key(project_id), lock_owner, ex=30 * 60)
    elif not rag_redis.acquire_index_lock(project_id, lock_owner):
        return {"project_id": project_id, "status": "locked"}

    queued_at = str(job.get("queued_at") or job.get("created_at") or "") or None
    started = datetime.now(timezone.utc)
    started_at = started.isoformat()
    report: dict[str, Any] = {
        "job_id": job_id,
        "project_id": project_id,
        "workspace_id": workspace_id,
        "workspace": str(workspace),
        "status": "running",
        "files_scanned": 0,
        "files_indexed": 0,
        "files_skipped_secret": 0,
        "chunks_indexed": 0,
        "errors": [],
        "queued_at": queued_at,
        "started_at": started_at,
        "created_at": queued_at or started_at,
        "updated_at": started_at,
    }
    existing_report = rag_redis.get_json(RagRedis.index_job_key(job_id))
    if isinstance(existing_report, dict) and existing_report.get("cancel_requested"):
        report["status"] = "cancelled"
        _write_job_summary(rag_redis, report)
        record_index_job(str(report.get("status") or "unknown"), duration_ms=float(report.get("duration_ms") or 0), chunks_indexed=int(report.get("chunks_indexed") or 0), errors_count=int(report.get("errors_count") or 0))
        rag_redis.release_index_lock(project_id, lock_owner)
        return report
    rag_redis.set_json(RagRedis.index_job_key(job_id), report, 86400)
    try:
        policy = _load_source_policy(job)
        qdrant = qdrant_client or QdrantClient(url=os.getenv("RAG_QDRANT_URL", os.getenv("QDRANT_URL", "http://qdrant:6333")))
        _ensure_collection(qdrant)
        mode = _index_mode(job)
        report["mode"] = mode
        _apply_delete_scope(qdrant, mode=mode, project_id=project_id, workspace_id=workspace_id, path_prefixes=job.get("path_prefixes") or [])
        index_run_id = str(job.get("index_run_id") or uuid.uuid4())
        git_branch = _git_value(workspace, "rev-parse", "--abbrev-ref", "HEAD")
        git_commit = _git_value(workspace, "rev-parse", "HEAD")

        points: list[qm.PointStruct] = []
        for path, metadata in scan_workspace_with_metadata(workspace, policy, include_patterns=job.get("include_patterns"), exclude_patterns=job.get("exclude_patterns")):
            report["files_scanned"] += 1
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
                findings = scan_secrets(text)
                if findings:
                    report["files_skipped_secret"] += 1
                    continue
                chunks = chunk_file(path, text)
                for chunk in chunks:
                    translation = translate_vi_to_en(chunk.text, redis_client=redis_client)
                    translated = translation["normalized_text_en"]
                    now = datetime.now(timezone.utc).isoformat()
                    payload = {
                        **metadata,
                        "project_id": project_id,
                        "index_run_id": index_run_id,
                        "workspace_id": workspace_id,
                        "chunk_id": _chunk_id(project_id, workspace_id, metadata["path"], chunk.chunk_index),
                        "file_name": Path(metadata["path"]).name,
                        "chunk_index": chunk.chunk_index,
                        "chunk_kind": chunk.kind,
                        "heading": chunk.heading,
                        "language": translation["language"],
                        "translation_status": translation["translation_status"],
                        "preserved_terms": translation["preserved_terms"],
                        "original_text": translation["original_text"],
                        "normalized_text_en": translated,
                        "translated_text": translated,
                        "chunk_text_original": translation["original_text"],
                        "chunk_text_en": translated,
                        "text": translated,
                        "content_hash": _sha256(chunk.text),
                        "git_branch": git_branch,
                        "git_commit": git_commit,
                        "created_at": now,
                        "updated_at": now,
                    }
                    _validate_payload(payload)
                    points.append(qm.PointStruct(id=_point_id(payload["chunk_id"]), vector=embed_text(translated), payload=payload))
                report["files_indexed"] += 1
                report["chunks_indexed"] += len(chunks)
            except Exception as exc:  # keep one bad file from aborting the job
                report["errors"].append({"path": str(path), "error": str(exc)})
        if points:
            qdrant.upsert(collection_name=COLLECTION, points=points)
        report["status"] = "ok" if not report["errors"] else "partial"
        if points and report["status"] == "ok" and mode in {"incremental", "force_project", "force_workspace"}:
            _delete_stale_chunks(qdrant, project_id=project_id, workspace_id=workspace_id if mode == "force_workspace" else None, index_run_id=index_run_id)
        return report
    except Exception as exc:
        report["status"] = "failed"
        report["errors"].append({"error": str(exc)})
        raise
    finally:
        finished = datetime.now(timezone.utc)
        report["finished_at"] = finished.isoformat()
        report["updated_at"] = report["finished_at"]
        report["duration_ms"] = round((finished - started).total_seconds() * 1000, 2)
        report["errors_count"] = len(report.get("errors", []))
        _write_job_summary(rag_redis, report)
        record_index_job(str(report.get("status") or "unknown"), duration_ms=float(report.get("duration_ms") or 0), chunks_indexed=int(report.get("chunks_indexed") or 0), errors_count=int(report.get("errors_count") or 0))
        rag_redis.release_index_lock(project_id, lock_owner)



def _write_job_summary(redis: RagRedis, report: dict[str, Any]) -> None:
    redis.set_json(RagRedis.index_job_key(str(report["job_id"])), report, 86400)
    summary = {
        "job_id": report.get("job_id"),
        "project_id": report.get("project_id"),
        "workspace_id": report.get("workspace_id"),
        "status": report.get("status"),
        "mode": report.get("mode"),
        "files_scanned": report.get("files_scanned", 0),
        "files_indexed": report.get("files_indexed", 0),
        "chunks_indexed": report.get("chunks_indexed", 0),
        "errors_count": report.get("errors_count", 0),
        "duration_ms": report.get("duration_ms"),
        "updated_at": report.get("updated_at"),
        "finished_at": report.get("finished_at"),
    }
    redis.set_json(f"rag:index:job-summary:{report['job_id']}", summary, 86400)
    try:
        pipe = redis.client.pipeline()
        pipe.hincrby("rag:index:metrics:jobs_by_status", str(report.get("status") or "unknown"), 1)
        pipe.incrbyfloat("rag:index:metrics:duration_ms_sum", float(report.get("duration_ms") or 0))
        pipe.incrby("rag:index:metrics:chunks_indexed_total", int(report.get("chunks_indexed") or 0))
        pipe.incrby("rag:index:metrics:errors_total", int(report.get("errors_count") or 0))
        if report.get("status") in {"failed", "partial"}:
            pipe.lpush("rag:index:recent-failed-jobs", summary["job_id"])
            pipe.ltrim("rag:index:recent-failed-jobs", 0, 9)
        pipe.execute()
    except Exception:
        pass

def main() -> None:
    redis_client = Redis.from_url(os.getenv("RAG_REDIS_URL", os.getenv("REDIS_URL", "redis://redis:6379/0")))
    print("rag-worker ready", flush=True)
    while True:
        try:
            job = RagRedis(redis_client).dequeue_index_job()
            process_job(job, redis_client=redis_client)
        except Exception as exc:
            print(f"indexing job failed: {exc}", flush=True)


def _load_source_policy(job: dict[str, Any]) -> SourcePolicy:
    policy_path = job.get("source_policy_path") or os.getenv("RAG_SOURCE_POLICY_PATH") or _repo_config("source-policy.yml")
    role_path = job.get("role_policy_path") or os.getenv("RAG_ROLE_POLICY_PATH") or _repo_config("role-policy.yml")
    return SourcePolicy.from_file(policy_path, role_path)


def _repo_config(name: str) -> str:
    return str(Path(__file__).resolve().parents[3] / "config" / name)


def _ensure_collection(client: QdrantClient) -> None:
    collections = {c.name for c in client.get_collections().collections}
    if COLLECTION not in collections:
        client.create_collection(collection_name=COLLECTION, vectors_config=qm.VectorParams(size=VECTOR_SIZE, distance=qm.Distance.COSINE))


def _index_mode(job: dict[str, Any]) -> str:
    mode = str(job.get("mode") or "")
    if mode:
        return mode
    return "force_project" if job.get("force_recreate") is True else "incremental"


def _filter(*, project_id: str | None = None, workspace_id: str | None = None, path_prefixes: list[str] | None = None, index_run_id: str | None = None, stale: bool = False) -> qm.Filter:
    must: list[Any] = []
    must_not: list[Any] = []
    if project_id:
        must.append(qm.FieldCondition(key="project_id", match=qm.MatchValue(value=project_id)))
    if workspace_id:
        must.append(qm.FieldCondition(key="workspace_id", match=qm.MatchValue(value=workspace_id)))
    if path_prefixes:
        must.append(qm.Filter(should=[qm.FieldCondition(key="path", match=qm.MatchText(text=prefix)) for prefix in path_prefixes]))
    if index_run_id and stale:
        must_not.append(qm.FieldCondition(key="index_run_id", match=qm.MatchValue(value=index_run_id)))
    return qm.Filter(must=must, must_not=must_not)


def _delete_by_filter(client: QdrantClient, qdrant_filter: qm.Filter) -> None:
    client.delete(collection_name=COLLECTION, points_selector=qm.FilterSelector(filter=qdrant_filter), wait=True)


def _apply_delete_scope(client: QdrantClient, *, mode: str, project_id: str, workspace_id: str, path_prefixes: list[str]) -> None:
    if mode == "recreate_collection":
        try:
            client.delete_collection(collection_name=COLLECTION)
        except Exception:
            pass
        client.create_collection(collection_name=COLLECTION, vectors_config=qm.VectorParams(size=VECTOR_SIZE, distance=qm.Distance.COSINE))
    elif mode == "force_project":
        _delete_by_filter(client, _filter(project_id=project_id))
    elif mode == "force_workspace":
        _delete_by_filter(client, _filter(project_id=project_id, workspace_id=workspace_id))
    elif mode == "path_subset" and path_prefixes:
        _delete_by_filter(client, _filter(project_id=project_id, workspace_id=workspace_id, path_prefixes=path_prefixes))


def _delete_stale_chunks(client: QdrantClient, *, project_id: str, workspace_id: str | None, index_run_id: str) -> None:
    """Delete obsolete chunks only after a full successful run has upserted fresh points."""
    _delete_by_filter(client, _filter(project_id=project_id, workspace_id=workspace_id, index_run_id=index_run_id, stale=True))


def embed_text(text: str) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return [digest[idx % len(digest)] / 255.0 for idx in range(VECTOR_SIZE)]



def _chunk_id(project_id: str, workspace_id: str, path: str, chunk_index: int) -> str:
    return _sha256(f"{project_id}:{workspace_id}:{path}:{chunk_index}")


_REQUIRED_PAYLOAD_KEYS = {
    "chunk_id", "project_id", "workspace_id", "index_run_id", "source_type", "security_level",
    "role_scopes", "path", "file_name", "file_ext", "language", "chunk_index",
    "chunk_text_original", "chunk_text_en", "content_hash", "git_branch",
    "git_commit", "created_at", "updated_at", "tags",
}


def _validate_payload(payload: dict[str, Any]) -> None:
    missing = sorted(key for key in _REQUIRED_PAYLOAD_KEYS if key not in payload)
    if missing:
        raise ValueError(f"Qdrant payload missing required keys: {', '.join(missing)}")


def _git_value(workspace: Path, *args: str) -> str:
    try:
        return subprocess.check_output(["git", *args], cwd=workspace, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "unknown"


def _point_id(chunk_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


if __name__ == "__main__":
    main()
