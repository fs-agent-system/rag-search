import pytest

pytestmark = pytest.mark.legacy_rag

from rag_api.redis_client import (
    ADMIN_AUDIT_TTL_SECONDS,
    CONTEXT_PACK_CACHE_TTL_SECONDS,
    EMBEDDING_CACHE_TTL_SECONDS,
    FEEDBACK_TTL_SECONDS,
    INDEX_JOB_SUMMARY_TTL_SECONDS,
    INDEX_JOB_TTL_SECONDS,
    INDEX_LOCK_TTL_SECONDS,
    INDEX_METRICS_TTL_SECONDS,
    RATE_LIMIT_TTL_SECONDS,
    RECENT_FAILED_JOBS_TTL_SECONDS,
    SEARCH_CACHE_TTL_SECONDS,
    TRANSLATION_CACHE_TTL_SECONDS,
    INDEX_QUEUE_KEY,
    RagRedis,
    stable_hash,
)


class FakeRedis:
    def __init__(self):
        self.store = {}
        self.ttl = {}
        self.queue = []

    def get(self, key):
        return self.store.get(key)

    def set(self, key, value, ex=None, nx=False):
        if nx and key in self.store:
            return False
        self.store[key] = value
        self.ttl[key] = ex
        return True

    def delete(self, key):
        self.store.pop(key, None)

    def lpush(self, key, value):
        self.queue.insert(0, (key, value))

    def brpop(self, key, timeout):
        assert key == INDEX_QUEUE_KEY
        assert timeout == 0
        queued_key, value = self.queue.pop()
        return queued_key, value

    def incr(self, key):
        self.store[key] = int(self.store.get(key) or 0) + 1
        return self.store[key]

    def expire(self, key, ex):
        self.ttl[key] = ex


def test_key_names_and_ttls_are_centralized():
    assert RagRedis.translation_key("abc") == "rag:translation:abc"
    assert RagRedis.embedding_key("abc") == "rag:embedding:abc"
    assert RagRedis.search_key("proj", "admin", "abc") == "rag:search:proj:admin:abc"
    assert RagRedis.context_pack_key("proj", "admin", "abc") == "rag:search:proj:admin:context-pack:abc"
    assert RagRedis.index_lock_key("proj") == "rag:index:lock:proj"
    assert RagRedis.index_job_key("job") == "rag:index:job:job"
    assert RagRedis.feedback_key("query") == "rag:feedback:query"
    assert RagRedis.index_job_summary_key("job") == "rag:index:job-summary:job"
    assert RagRedis.admin_audit_key() == "rag:admin:audit"
    assert RagRedis.index_metrics_jobs_by_status_key() == "rag:index:metrics:jobs_by_status"
    assert RagRedis.index_metrics_duration_key() == "rag:index:metrics:duration_ms_sum"
    assert RagRedis.index_metrics_chunks_key() == "rag:index:metrics:chunks_indexed_total"
    assert RagRedis.index_metrics_errors_key() == "rag:index:metrics:errors_total"
    assert RagRedis.recent_failed_jobs_key() == "rag:index:recent-failed-jobs"
    assert TRANSLATION_CACHE_TTL_SECONDS == 7 * 24 * 60 * 60
    assert EMBEDDING_CACHE_TTL_SECONDS == 7 * 24 * 60 * 60
    assert SEARCH_CACHE_TTL_SECONDS == 15 * 60
    assert CONTEXT_PACK_CACHE_TTL_SECONDS == 15 * 60
    assert INDEX_LOCK_TTL_SECONDS == 30 * 60
    assert RATE_LIMIT_TTL_SECONDS == 60
    assert INDEX_JOB_TTL_SECONDS == 24 * 60 * 60
    assert INDEX_JOB_SUMMARY_TTL_SECONDS == 24 * 60 * 60
    assert INDEX_METRICS_TTL_SECONDS == 7 * 24 * 60 * 60
    assert ADMIN_AUDIT_TTL_SECONDS == 7 * 24 * 60 * 60
    assert RECENT_FAILED_JOBS_TTL_SECONDS == 7 * 24 * 60 * 60
    assert FEEDBACK_TTL_SECONDS == 24 * 60 * 60


def test_index_queue_uses_lpush_and_brpop_zero_timeout():
    redis = RagRedis(FakeRedis())
    job = {"job_id": "idx_1", "project_id": "proj"}

    redis.enqueue_index_job(job)

    assert redis.dequeue_index_job() == job


def test_index_lock_rejects_concurrent_project_indexing():
    fake = FakeRedis()
    redis = RagRedis(fake)

    assert redis.acquire_index_lock("proj", "owner-1") is True
    assert redis.acquire_index_lock("proj", "owner-2") is False
    assert fake.ttl["rag:index:lock:proj"] == INDEX_LOCK_TTL_SECONDS
    redis.release_index_lock("proj", "owner-2")
    assert "rag:index:lock:proj" in fake.store
    redis.release_index_lock("proj", "owner-1")
    assert "rag:index:lock:proj" not in fake.store


def test_rate_limit_key_hashes_raw_api_key():
    raw_key = "secret-api-key"
    key = RagRedis.rate_limit_key(raw_key)

    assert key == f"rag:rate-limit:{stable_hash(raw_key)}"
    assert raw_key not in key
