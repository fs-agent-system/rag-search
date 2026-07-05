from __future__ import annotations

from collections import Counter
from threading import Lock

_lock = Lock()
_requests: Counter[tuple[str, str, int]] = Counter()
_query_count: Counter[str] = Counter()
_query_duration_ms = 0.0


def record_request(method: str, path: str, status_code: int) -> None:
    with _lock:
        _requests[(method, path, status_code)] += 1


def record_query(status: str, duration_ms: float) -> None:
    global _query_duration_ms
    with _lock:
        _query_count[status] += 1
        _query_duration_ms += duration_ms


def render_prometheus() -> str:
    lines = [
        "# HELP rag_api_requests_total Total HTTP requests.",
        "# TYPE rag_api_requests_total counter",
    ]
    with _lock:
        for (method, path, status_code), count in sorted(_requests.items()):
            lines.append(f'rag_api_requests_total{{method="{method}",path="{path}",status_code="{status_code}"}} {count}')
        lines.extend(["# HELP rag_query_total Total RAG search queries.", "# TYPE rag_query_total counter"])
        for status, count in sorted(_query_count.items()):
            lines.append(f'rag_query_total{{status="{status}"}} {count}')
        lines.extend(["# HELP rag_query_duration_ms_sum Total RAG search duration in milliseconds.", "# TYPE rag_query_duration_ms_sum counter", f"rag_query_duration_ms_sum {_query_duration_ms}"])
    return "\n".join(lines) + "\n"
