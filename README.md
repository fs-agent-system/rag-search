# Hermes Brain Agentic Wiki

Hermes Brain Agentic Wiki is the primary memory layer for Hermes Agent. It stores durable, compiled project knowledge as a Git-native Markdown wiki, exposes a FastAPI recall/search/writeback API, and keeps databases in supporting roles instead of making vector search the source of truth.

## Start Hermes Brain

Create a runtime environment file from the documented template before starting containers:

```bash
cp .env.example .env
# Edit .env before exposing staging. Keep non-default secrets for any enabled legacy RAG services.
```

Start the Hermes Brain API with the Docker Compose profile and explicit services so the legacy `rag-api` service does not bind the same port:

```bash
docker compose --profile hermes-brain-primary up --build hermes-brain-api postgres
```

Services:

- Hermes Brain API: <http://localhost:9715>
- PostgreSQL metadata/audit database: `localhost:5432`
- Markdown wiki source of truth: [`hermes-brain/`](hermes-brain/)

### Storage model

- **Markdown wiki is the source of truth.** Compiled pages under `hermes-brain/wiki/` are the durable knowledge Hermes should read first and cite for project-specific answers.
- **Qdrant is secondary only.** Use vector indexes as an optional recall accelerator or fallback after compiled wiki recall works; do not treat Qdrant chunks as canonical knowledge.
- **Redis is runtime state.** Use Redis for ephemeral queues, locks, caches, rate limits, and other runtime coordination, not durable wiki content.
- **PostgreSQL stores metadata and audit.** PostgreSQL records wiki page metadata, source records, patch proposals, lint/verification records, and audit events; wiki body text remains in Markdown.

## Hermes Brain API endpoints

All examples below assume the Hermes Brain API is listening on `http://localhost:9715`.

### `GET /health`

Checks whether the Hermes Brain API process is alive.

```bash
curl http://localhost:9715/health
```

### `POST /wiki/recall`

Reads compiled wiki pages first and returns an answer context plus the page summaries used to build it.

```bash
curl -X POST http://localhost:9715/wiki/recall \
  -H 'content-type: application/json' \
  -d '{
    "query": "How does Hermes Brain store durable knowledge?",
    "role": "technical-lead",
    "project": "hermes-agent-workflow",
    "max_pages": 5,
    "verify": false
  }'
```

### `GET /wiki/page/{page_id}`

Fetches one compiled wiki page by `page_id` and returns its frontmatter, summary fields, and Markdown body.

```bash
curl http://localhost:9715/wiki/page/adr-0001-agentic-wiki-memory-layer
```

### `POST /wiki/search`

Searches compiled wiki pages and returns ranked page summaries without constructing a full recall context.

```bash
curl -X POST http://localhost:9715/wiki/search \
  -H 'content-type: application/json' \
  -d '{
    "query": "Qdrant secondary Redis runtime PostgreSQL audit",
    "max_pages": 10
  }'
```

### `POST /sources/ingest`

Appends a raw source ingestion record for later compilation into the Markdown wiki.

```bash
curl -X POST http://localhost:9715/sources/ingest \
  -H 'content-type: application/json' \
  -d '{
    "source_path": "raw/docs/hermes-brain-note.md",
    "source_type": "markdown_doc",
    "actor_role": "project-coordinator",
    "compile_mode": "update_related_pages",
    "content": "Source material to compile into durable wiki knowledge."
  }'
```

### `POST /wiki/propose-patch`

Creates a pending patch proposal instead of rewriting a compiled page directly.

```bash
curl -X POST http://localhost:9715/wiki/propose-patch \
  -H 'content-type: application/json' \
  -d '{
    "page_id": "adr-0001-agentic-wiki-memory-layer",
    "actor_role": "developer-backend",
    "reason": "Document updated storage responsibilities",
    "patch": "@@ proposed markdown diff @@"
  }'
```

### `POST /wiki/lint`

Runs wiki lint rules for all pages or for one page when `page_id` is supplied.

```bash
curl -X POST http://localhost:9715/wiki/lint \
  -H 'content-type: application/json' \
  -d '{}'
```

### `POST /wiki/verify-claim`

Checks a claim against compiled wiki evidence before any verification fallback.

```bash
curl -X POST http://localhost:9715/wiki/verify-claim \
  -H 'content-type: application/json' \
  -d '{
    "claim": "Hermes Brain treats Markdown wiki pages as the source of truth.",
    "max_pages": 5
  }'
```


## Wiki-first helper scripts

Use the `scripts/wiki-*.sh` helpers for Hermes Brain workflows before reaching for any legacy RAG script. They target `HERMES_BRAIN_API_URL` when set and otherwise fall back to `RAG_API_URL` or `http://localhost:9715`.

```bash
# Recall answer context from compiled Markdown wiki pages.
scripts/wiki-recall.sh "How does Hermes Brain store durable knowledge?"

# Search compiled wiki page summaries without constructing a full recall context.
scripts/wiki-search.sh "Qdrant secondary Redis runtime PostgreSQL audit"

# Append raw source material for later wiki compilation.
scripts/wiki-ingest-source.sh raw/docs/hermes-brain-note.md "Source material to compile into durable wiki knowledge."

# Run wiki lint for all pages, or pass a page_id as the first argument.
scripts/wiki-lint.sh

# Verify a claim against compiled wiki evidence.
scripts/wiki-verify-claim.sh "Hermes Brain treats Markdown wiki pages as the source of truth."
```

Legacy compatibility scripts live under `legacy/scripts/` with the `legacy-rag-` prefix (`legacy/scripts/legacy-rag-search.sh`, `legacy/scripts/legacy-rag-index-workspace.sh`, and `legacy/scripts/legacy-rag-reset-qdrant.sh`) and print a deprecation warning before calling old `/v1/*` or Qdrant endpoints. New Hermes users should prefer the wiki-first scripts above.

## Validate local configuration

```bash
docker compose config
python - <<'PY'
import yaml
for path in ['config/role-policy.yml', 'config/source-policy.yml', 'config/glossary.vi-en.yml', 'config/chunking-policy.yml']:
    with open(path, encoding='utf-8') as fh:
        yaml.safe_load(fh)
    print(path, 'ok')
PY
```

## Tests

Unit tests are organized by owning service and are designed to run in CI without external services. Run all non-integration tests from the repository root with:

```bash
PYTHONPATH=legacy/rag-api:legacy/rag-worker:apps/hermes-brain-api pytest -m "not integration"
```

Run tests for an individual service with the matching application path on `PYTHONPATH`:

```bash
PYTHONPATH=apps/hermes-brain-api pytest apps/hermes-brain-api/tests
PYTHONPATH=legacy/rag-api pytest legacy/rag-api/tests
PYTHONPATH=legacy/rag-worker pytest legacy/rag-worker/tests
```

Monorepo integration tests remain under `tests/integration/` and can be run explicitly after any required services are available:

```bash
PYTHONPATH=legacy/rag-api:legacy/rag-worker pytest tests/integration -m integration
```

## Legacy / compatibility mode

The original Hermes Multi-Agent RAG API is still available for compatibility while Hermes Brain becomes the primary workflow. In this mode, FastAPI indexes workspace documents into Qdrant, uses Redis for RAG worker runtime coordination, and exposes the existing `/v1/*` RAG endpoints.

Start the legacy RAG stack with the compatibility profile:

```bash
cp .env.example .env
# Edit .env and replace RAG_API_KEY and RAG_ADMIN_TOKEN before exposing staging.
docker compose --profile legacy-rag-compat up --build rag-api rag-worker qdrant redis
```

`.env.example` is only a template/reference for required variables. Docker Compose loads `.env` for `rag-api` and `rag-worker`, so do not rely on `.env.example` as a runtime secret source. Before exposing a staging deployment, set strong non-default values for `RAG_API_KEY` and `RAG_ADMIN_TOKEN` in `.env`.

Legacy services:

- Qdrant: <http://localhost:6333>
- Redis: `localhost:6379`
- RAG API: <http://localhost:9715>

### Legacy health check

```bash
curl http://localhost:9715/v1/health
```

Expected MVP response includes `status: ok`, `service: hermes-rag-api`, Qdrant/Redis status fields, and version.

### Legacy index workspace

```bash
curl -X POST http://localhost:9715/v1/index/workspace \
  -H 'content-type: application/json' \
  -H "Authorization: Bearer ${RAG_API_KEY:-change-me}" \
  -d '{
    "project_id": "claw3d-hermes",
    "workspace_id": "main-workspace",
    "workspace_path": "/workspace",
    "force_recreate": false,
    "include_patterns": ["**/*.md", "**/*.ts", "**/*.py", "**/*.yml"],
    "exclude_patterns": ["**/node_modules/**", "**/.git/**", "**/.env"],
    "translate_vi_to_en": true
  }'
```

The worker mounts the same `/config` and read-only `/workspace` paths as the API.

### Legacy search

```bash
curl -X POST http://localhost:9715/v1/rag/search \
  -H 'content-type: application/json' \
  -H "Authorization: Bearer ${RAG_API_KEY:-change-me}" \
  -d '{
    "project_id": "claw3d-hermes",
    "workspace_id": "main-workspace",
    "role": "technical-lead",
    "query": "Tìm kiến trúc RAG cho Hermes Agent dùng Qdrant và Redis",
    "query_language": "vi",
    "top_k": 8,
    "source_types": ["docs", "architecture", "devops_config"],
    "path_prefixes": ["docs/"],
    "translate_query": true,
    "include_original_text": true,
    "include_translated_text": true
  }'
```

### Legacy integration tests

Integration tests require Qdrant and Redis from Docker Compose. Start the services, then opt in with `RUN_RAG_INTEGRATION=1`:

```bash
docker compose --profile legacy-rag-compat up -d qdrant redis
RUN_RAG_INTEGRATION=1 PYTHONPATH=legacy/rag-api:legacy/rag-worker pytest -m integration
```

The integration suite indexes a temporary sample workspace, searches it as `technical-lead`, `account-manager`, `devops`, and `designer`, and fails with explicit role/source/security messages when forbidden content is returned or secret files are indexed.

## Production hardening

- API logs are structured JSON and redact credential-shaped fields. Query audit logs record `query_hash` only, never the raw query.
- Prometheus-compatible process metrics are exposed at `GET /metrics` for the legacy RAG API.
- Redis-backed rate limiting is enabled for authenticated legacy RAG API calls (`RAG_RATE_LIMIT_PER_MINUTE`).
- Destructive legacy admin operations require both `Authorization: Bearer $RAG_API_KEY` and `X-Admin-Token: $RAG_ADMIN_TOKEN`.
- Docker Compose mounts the workspace read-only (`./:/workspace:ro`) and config read-only (`./config:/config:ro`) for legacy RAG services.
- Qdrant backup and restore notes are documented in [docs/QDRANT_BACKUP_RESTORE.md](docs/QDRANT_BACKUP_RESTORE.md), but Qdrant remains a secondary index for Hermes Brain.
