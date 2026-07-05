# Hermes Multi-Agent RAG

MVP repository for a Hermes Agent RAG service using FastAPI, Qdrant, Redis, a Python indexing worker, and a TypeScript MCP bridge.

## Start

Create a runtime environment file from the documented template before starting the containers:

```bash
cp .env.example .env
# Edit .env and replace RAG_API_KEY and RAG_ADMIN_TOKEN before exposing staging.
docker compose up --build
```

`.env.example` is only a template/reference for required variables. Docker Compose loads `.env` for `rag-api` and `rag-worker`, so do not rely on `.env.example` as a runtime secret source. Before exposing a staging deployment, set strong non-default values for `RAG_API_KEY` and `RAG_ADMIN_TOKEN` in `.env`.

Services:

- Qdrant: <http://localhost:6333>
- Redis: `localhost:6379`
- RAG API: <http://localhost:9715>

## Health check

```bash
curl http://localhost:9715/v1/health
```

Expected MVP response includes `status: ok`, `service: hermes-rag-api`, Qdrant/Redis status fields, and version.

## Index workspace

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

## Search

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

Unit tests are designed to run in CI without external services:

```bash
PYTHONPATH=apps/rag-api:apps/rag-worker pytest -m "not integration"
```

Integration tests require Qdrant and Redis from Docker Compose. Start the services, then opt in with `RUN_RAG_INTEGRATION=1`:

```bash
docker compose up -d qdrant redis
RUN_RAG_INTEGRATION=1 PYTHONPATH=apps/rag-api:apps/rag-worker pytest -m integration
```

The integration suite indexes a temporary sample workspace, searches it as `technical-lead`, `account-manager`, `devops`, and `designer`, and fails with explicit role/source/security messages when forbidden content is returned or secret files are indexed.

## Production hardening

- API logs are structured JSON and redact credential-shaped fields. Query audit logs record `query_hash` only, never the raw query.
- Prometheus-compatible process metrics are exposed at `GET /metrics`.
- Redis-backed rate limiting is enabled for authenticated API calls (`RAG_RATE_LIMIT_PER_MINUTE`).
- Destructive admin operations require both `Authorization: Bearer $RAG_API_KEY` and `X-Admin-Token: $RAG_ADMIN_TOKEN`.
- Docker Compose mounts the workspace read-only (`./:/workspace:ro`) and config read-only (`./config:/config:ro`).
- Qdrant backup and restore notes are documented in [docs/QDRANT_BACKUP_RESTORE.md](docs/QDRANT_BACKUP_RESTORE.md).
