# Redis Runtime State

Redis is runtime state only. Durable long-term memory belongs in compiled wiki pages under `hermes-brain/wiki/` or in PostgreSQL metadata/audit storage when that backend is introduced. Redis keys must be safe to lose and must either be a queue/lock primitive or carry a TTL.

## Key classification

| Class | Key pattern | Owner | TTL | Durable destination |
| --- | --- | --- | --- | --- |
| long-term memory | none in Redis | compiled wiki / future PostgreSQL | n/a | `hermes-brain/wiki/**/*.md` for reusable knowledge; PostgreSQL for metadata and audit history when available |
| recent context | `rag:search:{project_id}:{role}:context-pack:{hash}` | RAG API | 15 minutes | Recomputed from compiled wiki pages |
| queue | `rag:index:queue` | RAG API / worker | no TTL while pending | Job payload is runtime work; job status summaries have TTL |
| locks | `rag:index:lock:{project_id}` | RAG API / worker | 30 minutes | Not durable; prevents concurrent wiki/index writes |
| temporary cache | `rag:search:{project_id}:{role}:{hash}` | RAG API | 15 minutes | Recomputed from compiled wiki pages |
| temporary cache | `rag:translation:{hash}` | RAG API / worker | 7 days | Recomputed by translation provider |
| temporary cache | `rag:embedding:{hash}` | RAG API / worker | 7 days | Recomputed by embedding provider |
| temporary cache | `rag:feedback:{query_or_context_id}` | RAG API | 24 hours | PostgreSQL metadata/audit storage when available |
| runtime job status | `rag:index:job:{job_id}` | RAG API / worker | 24 hours | PostgreSQL metadata when available |
| runtime job status | `rag:index:job-summary:{job_id}` | worker | 24 hours | PostgreSQL metadata when available |
| runtime metrics | `rag:index:metrics:*` | worker | 7 days | Metrics backend / PostgreSQL aggregates when available |
| runtime audit tail | `rag:admin:audit` | RAG API | 7 days | PostgreSQL audit table when available |
| runtime failure list | `rag:index:recent-failed-jobs` | worker | 7 days | PostgreSQL job metadata when available |
| locks / abuse control | `rag:rate-limit:{api_key_hash}` | RAG API | 60 seconds | Not durable |

## Rules

- Do not store long-term memory, reusable decisions, wiki content, or source-derived knowledge in Redis.
- Store reusable knowledge as compiled wiki pages and index metadata with page/source identifiers.
- Keep Redis for ingest queues, lint/index queues, write/index locks, temporary recall caches, and short-lived recent context.
- New cache, runtime status, audit-tail, and metrics keys must define TTL constants in `rag_api.redis_client` before use.
