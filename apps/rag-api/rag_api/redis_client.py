from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from typing import Any

from redis import Redis

from .config import settings

TRANSLATION_CACHE_TTL_SECONDS = 7 * 24 * 60 * 60
EMBEDDING_CACHE_TTL_SECONDS = 7 * 24 * 60 * 60
SEARCH_CACHE_TTL_SECONDS = 15 * 60
CONTEXT_PACK_CACHE_TTL_SECONDS = 15 * 60
INDEX_LOCK_TTL_SECONDS = 30 * 60
RATE_LIMIT_TTL_SECONDS = 60
INDEX_JOB_TTL_SECONDS = 24 * 60 * 60
INDEX_JOB_SUMMARY_TTL_SECONDS = 24 * 60 * 60
INDEX_METRICS_TTL_SECONDS = 7 * 24 * 60 * 60
ADMIN_AUDIT_TTL_SECONDS = 7 * 24 * 60 * 60
RECENT_FAILED_JOBS_TTL_SECONDS = 7 * 24 * 60 * 60
FEEDBACK_TTL_SECONDS = 24 * 60 * 60

INDEX_QUEUE_KEY = "rag:index:queue"


def stable_hash(value: Any) -> str:
    if isinstance(value, str):
        raw = value
    else:
        raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class RagRedis:
    def __init__(self, client: Redis):
        self.client = client

    @classmethod
    def from_url(cls, url: str | None = None, **kwargs: Any) -> "RagRedis":
        return cls(Redis.from_url(url or settings.redis_url, **kwargs))

    @staticmethod
    def translation_key(hash_value: str) -> str:
        return f"rag:translation:{hash_value}"

    @staticmethod
    def embedding_key(hash_value: str) -> str:
        return f"rag:embedding:{hash_value}"

    @staticmethod
    def search_key(project_id: str, role: str, query_hash: str) -> str:
        return f"rag:search:{project_id}:{role}:{query_hash}"

    @staticmethod
    def context_pack_key(project_id: str, role: str, query_hash: str) -> str:
        return f"rag:search:{project_id}:{role}:context-pack:{query_hash}"

    @staticmethod
    def index_lock_key(project_id: str) -> str:
        return f"rag:index:lock:{project_id}"

    @staticmethod
    def index_job_key(job_id: str) -> str:
        return f"rag:index:job:{job_id}"

    @staticmethod
    def rate_limit_key(api_key: str) -> str:
        return f"rag:rate-limit:{stable_hash(api_key)}"

    @staticmethod
    def feedback_key(query_id: str) -> str:
        return f"rag:feedback:{query_id}"

    @staticmethod
    def index_job_summary_key(job_id: str) -> str:
        return f"rag:index:job-summary:{job_id}"

    @staticmethod
    def admin_audit_key() -> str:
        return "rag:admin:audit"

    @staticmethod
    def index_metrics_jobs_by_status_key() -> str:
        return "rag:index:metrics:jobs_by_status"

    @staticmethod
    def index_metrics_duration_key() -> str:
        return "rag:index:metrics:duration_ms_sum"

    @staticmethod
    def index_metrics_chunks_key() -> str:
        return "rag:index:metrics:chunks_indexed_total"

    @staticmethod
    def index_metrics_errors_key() -> str:
        return "rag:index:metrics:errors_total"

    @staticmethod
    def recent_failed_jobs_key() -> str:
        return "rag:index:recent-failed-jobs"

    def get_json(self, key: str) -> Any | None:
        raw = self.client.get(key)
        if raw is None:
            return None
        return json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)

    def set_json(self, key: str, payload: Any, ttl_seconds: int) -> None:
        self.client.set(key, json.dumps(payload, ensure_ascii=False), ex=ttl_seconds)

    def enqueue_index_job(self, job: dict[str, Any]) -> None:
        self.client.lpush(INDEX_QUEUE_KEY, json.dumps(job, ensure_ascii=False, sort_keys=True))

    def dequeue_index_job(self) -> dict[str, Any]:
        _, raw = self.client.brpop(INDEX_QUEUE_KEY, 0)
        return json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)

    def acquire_index_lock(self, project_id: str, owner: str) -> bool:
        return bool(self.client.set(self.index_lock_key(project_id), owner, nx=True, ex=INDEX_LOCK_TTL_SECONDS))

    def release_index_lock(self, project_id: str, owner: str) -> None:
        key = self.index_lock_key(project_id)
        current = self.client.get(key)
        if isinstance(current, bytes):
            current = current.decode("utf-8")
        if current == owner:
            self.client.delete(key)

    def hit_rate_limit(self, api_key: str, limit: int) -> bool:
        key = self.rate_limit_key(api_key)
        count = int(self.client.incr(key))
        if count == 1:
            self.client.expire(key, RATE_LIMIT_TTL_SECONDS)
        return count > limit


@lru_cache(maxsize=1)
def get_redis() -> RagRedis:
    return RagRedis.from_url(socket_connect_timeout=settings.request_timeout_seconds, socket_timeout=settings.request_timeout_seconds)
