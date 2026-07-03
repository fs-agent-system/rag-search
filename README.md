# Hermes Multi-Agent RAG

MVP repository for a Hermes Agent RAG service using FastAPI, Qdrant, Redis, a Python indexing worker, and a TypeScript MCP bridge.

## Start

```bash
cp .env.example .env
docker compose up --build
```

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
  -H "x-api-key: ${RAG_API_KEY:-change-me}" \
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
  -H "x-api-key: ${RAG_API_KEY:-change-me}" \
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
