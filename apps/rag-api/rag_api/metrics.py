from __future__ import annotations

from collections import Counter
from threading import Lock
from typing import Any

_lock = Lock()
_requests: Counter[tuple[str, str, int]] = Counter()
_query_count: Counter[str] = Counter()
_query_duration_ms = 0.0
_query_latency_buckets = (50, 100, 250, 500, 1000, 2500, 5000, 10000)
_query_latency: Counter[float] = Counter()
_cache_events: Counter[tuple[str, str]] = Counter()
_index_jobs: Counter[str] = Counter()
_indexing_duration_ms = 0.0
_chunks_indexed_total = 0
_indexing_errors_total = 0


def record_request(method: str, path: str, status_code: int) -> None:
    with _lock:
        _requests[(method, path, status_code)] += 1


def record_query(status: str, duration_ms: float) -> None:
    global _query_duration_ms
    with _lock:
        _query_count[status] += 1
        _query_duration_ms += duration_ms
        for bucket in _query_latency_buckets:
            if duration_ms <= bucket:
                _query_latency[float(bucket)] += 1
        _query_latency[float("inf")] += 1


def record_cache_event(cache: str, result: str) -> None:
    if result not in {"hit", "miss"}:
        result = "miss"
    with _lock:
        _cache_events[(cache, result)] += 1


def record_index_job(status: str, *, duration_ms: float = 0.0, chunks_indexed: int = 0, errors_count: int = 0) -> None:
    global _indexing_duration_ms, _chunks_indexed_total, _indexing_errors_total
    with _lock:
        _index_jobs[status] += 1
        _indexing_duration_ms += max(duration_ms, 0.0)
        _chunks_indexed_total += max(chunks_indexed, 0)
        _indexing_errors_total += max(errors_count, 0)


def metrics_snapshot() -> dict[str, Any]:
    with _lock:
        return {
            "requests_total": sum(_requests.values()),
            "searches_total": sum(_query_count.values()),
            "errors_total": sum(count for status, count in _query_count.items() if status == "error"),
            "requests_by_status": {str(status): count for (_, _, status), count in _requests.items()},
            "queries_by_status": dict(_query_count),
            "cache": {f"{cache}_{result}": count for (cache, result), count in _cache_events.items()},
            "index_jobs_by_status": dict(_index_jobs),
            "indexing_duration_ms_sum": _indexing_duration_ms,
            "chunks_indexed_total": _chunks_indexed_total,
            "indexing_errors_total": _indexing_errors_total,
        }


def _label(value: str) -> str:
    return value.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def render_prometheus() -> str:
    lines = [
        "# HELP rag_api_requests_total Total HTTP requests.",
        "# TYPE rag_api_requests_total counter",
    ]
    with _lock:
        for (method, path, status_code), count in sorted(_requests.items()):
            lines.append(f'rag_api_requests_total{{method="{_label(method)}",path="{_label(path)}",status_code="{status_code}"}} {count}')
        lines.extend(["# HELP rag_query_total Total RAG search queries.", "# TYPE rag_query_total counter"])
        for status, count in sorted(_query_count.items()):
            lines.append(f'rag_query_total{{status="{_label(status)}"}} {count}')
        lines.extend(["# HELP rag_query_duration_ms_sum Total RAG search duration in milliseconds.", "# TYPE rag_query_duration_ms_sum counter", f"rag_query_duration_ms_sum {_query_duration_ms}"])
        lines.extend(["# HELP rag_query_latency_ms RAG search latency histogram in milliseconds.", "# TYPE rag_query_latency_ms histogram"])
        for bucket, count in sorted(_query_latency.items()):
            le = "+Inf" if bucket == float("inf") else str(int(bucket))
            lines.append(f'rag_query_latency_ms_bucket{{le="{le}"}} {count}')
        lines.append(f"rag_query_latency_ms_count {sum(_query_count.values())}")
        lines.append(f"rag_query_latency_ms_sum {_query_duration_ms}")
        lines.extend(["# HELP rag_cache_events_total RAG cache hits and misses.", "# TYPE rag_cache_events_total counter"])
        for (cache, result), count in sorted(_cache_events.items()):
            lines.append(f'rag_cache_events_total{{cache="{_label(cache)}",result="{_label(result)}"}} {count}')
        lines.extend(["# HELP rag_index_jobs_total Index jobs by final status.", "# TYPE rag_index_jobs_total counter"])
        for status, count in sorted(_index_jobs.items()):
            lines.append(f'rag_index_jobs_total{{status="{_label(status)}"}} {count}')
        lines.extend([
            "# HELP rag_indexing_duration_ms_sum Total indexing duration in milliseconds.",
            "# TYPE rag_indexing_duration_ms_sum counter",
            f"rag_indexing_duration_ms_sum {_indexing_duration_ms}",
            "# HELP rag_chunks_indexed_total Total chunks indexed.",
            "# TYPE rag_chunks_indexed_total counter",
            f"rag_chunks_indexed_total {_chunks_indexed_total}",
            "# HELP rag_indexing_errors_total Total indexing errors.",
            "# TYPE rag_indexing_errors_total counter",
            f"rag_indexing_errors_total {_indexing_errors_total}",
        ])
    return "\n".join(lines) + "\n"
