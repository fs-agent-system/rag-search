# API

This repository currently documents two API surfaces:

1. **Hermes Brain API**: the wiki-first memory API used by Hermes Agent through the MCP bridge.
2. **Legacy RAG API**: the older `/v1` Qdrant/Redis RAG API kept for compatibility.

## Hermes Brain API

Default local base URL: `http://localhost:9715`.

Protected endpoints require:

```http
Authorization: Bearer <HERMES_BRAIN_API_KEY>
```

Admin/write endpoints additionally require:

```http
x-admin-token: <HERMES_BRAIN_ADMIN_TOKEN>
```

### Environment variables

| Variable | Purpose |
| --- | --- |
| `HERMES_BRAIN_API_URL` | Base URL used by MCP bridge, helper scripts, and Admin CMS when calling Hermes Brain API. |
| `HERMES_BRAIN_API_KEY` | Bearer token for protected Hermes Brain API endpoints. |
| `HERMES_BRAIN_ADMIN_TOKEN` | Admin token for write/maintenance endpoints. |
| `HERMES_BRAIN_PATH` | Filesystem root containing Markdown wiki, sources, patch proposals, and lint reports. |
| `DATABASE_URL` | Optional PostgreSQL connection string for page metadata and verification records. |

### GET /health

Returns service status.

```bash
curl -s "${HERMES_BRAIN_API_URL:-http://localhost:9715}/health"
```

### POST /wiki/recall

Recalls compiled wiki context for a query. Use this as the primary Hermes memory lookup tool.

```bash
curl -s -X POST "${HERMES_BRAIN_API_URL:-http://localhost:9715}/wiki/recall" \
  -H "Authorization: Bearer $HERMES_BRAIN_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How does Hermes Brain ingest source material?",
    "role": "backend",
    "project": "hermes",
    "max_pages": 5,
    "verify": false
  }'
```

Request fields:

- `query` (required): natural-language lookup query.
- `role` (optional): agent or team role requesting context.
- `project` (optional): project namespace.
- `max_pages` (optional, default `5`, max `25`): number of wiki pages to return.
- `verify` (optional, default `false`): request verification fallback when available.

### POST /wiki/search

Searches compiled wiki pages and returns summaries.

```bash
curl -s -X POST "${HERMES_BRAIN_API_URL:-http://localhost:9715}/wiki/search" \
  -H "Authorization: Bearer $HERMES_BRAIN_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "MCP bridge configuration",
    "max_pages": 10
  }'
```

### GET /wiki/page/{page_id}

Reads a compiled wiki page by `page_id`.

```bash
PAGE_ID="runbooks/setup-hermes-agent"

curl -s "${HERMES_BRAIN_API_URL:-http://localhost:9715}/wiki/page/${PAGE_ID}" \
  -H "Authorization: Bearer $HERMES_BRAIN_API_KEY"
```

### POST /sources/ingest

Ingests raw source material into Hermes Brain. This is an admin/write endpoint.

```bash
curl -s -X POST "${HERMES_BRAIN_API_URL:-http://localhost:9715}/sources/ingest" \
  -H "Authorization: Bearer $HERMES_BRAIN_API_KEY" \
  -H "x-admin-token: $HERMES_BRAIN_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "source_path": "imports/incident-2026-07-05.md",
    "source_type": "incident_note",
    "actor_role": "devops",
    "compile_mode": "update_related_pages",
    "content": "# Incident note\nReusable operational facts go here."
  }'
```

### POST /wiki/propose-patch

Creates a reviewed patch proposal for a compiled wiki page. Agents should use this instead of directly editing compiled wiki pages.

```bash
curl -s -X POST "${HERMES_BRAIN_API_URL:-http://localhost:9715}/wiki/propose-patch" \
  -H "Authorization: Bearer $HERMES_BRAIN_API_KEY" \
  -H "x-admin-token: $HERMES_BRAIN_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "page_id": "architecture/memory-layer",
    "actor_role": "backend",
    "reason": "Document MCP bridge priority order for Hermes Agent.",
    "patch": "--- a/wiki/architecture/memory-layer.md\n+++ b/wiki/architecture/memory-layer.md\n@@\n+Prefer wiki_recall before legacy RAG aliases.\n"
  }'
```

### POST /wiki/lint

Runs wiki lint checks globally or for a specific page. This is an admin/maintenance endpoint.

```bash
curl -s -X POST "${HERMES_BRAIN_API_URL:-http://localhost:9715}/wiki/lint" \
  -H "Authorization: Bearer $HERMES_BRAIN_API_KEY" \
  -H "x-admin-token: $HERMES_BRAIN_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "page_id": "architecture/memory-layer"
  }'
```

To lint all pages, send `{}`.

### POST /wiki/verify-claim

Checks a claim against compiled wiki evidence.

```bash
curl -s -X POST "${HERMES_BRAIN_API_URL:-http://localhost:9715}/wiki/verify-claim" \
  -H "Authorization: Bearer $HERMES_BRAIN_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "claim": "Hermes Brain stores canonical knowledge in Markdown wiki files.",
    "max_pages": 5
  }'
```

## Hermes Brain MCP tools

The MCP bridge targets `HERMES_BRAIN_API_URL` when set, otherwise `http://hermes-brain-api:9715`. Configure Hermes to prefer the wiki-first tools:

1. `wiki_recall` -> `POST /wiki/recall`
2. `wiki_context_pack` -> `POST /wiki/recall` with context-pack formatting
3. `wiki_read_page` -> `GET /wiki/page/{page_id}`

Additional wiki-first tools:

- `wiki_search` -> `POST /wiki/search`
- `wiki_ingest_source` -> `POST /sources/ingest`
- `wiki_propose_patch` -> `POST /wiki/propose-patch`
- `wiki_write_back` -> `POST /wiki/propose-patch` as a patch-style write-back proposal
- `wiki_lint` -> `POST /wiki/lint`
- `wiki_verify_claim` -> `POST /wiki/verify-claim`

Example Hermes MCP configuration:

```json
{
  "mcpServers": {
    "hermes-brain": {
      "command": "node",
      "args": ["/workspace/rag-search/apps/mcp-rag-bridge/dist/index.js"],
      "env": {
        "HERMES_BRAIN_API_URL": "http://hermes-brain-api:9715",
        "HERMES_BRAIN_API_KEY": "${HERMES_BRAIN_API_KEY}",
        "HERMES_BRAIN_ADMIN_TOKEN": "${HERMES_BRAIN_ADMIN_TOKEN}"
      }
    }
  }
}
```

Deprecated compatibility aliases remain available temporarily for migration only. New agents should use `wiki_*` names:

- `project_rag_search` -> `wiki_search` (deprecated)
- `project_rag_recall` -> `wiki_recall` (deprecated)
- `project_rag_context_pack` -> `wiki_context_pack` (deprecated)

## Wiki-first shell scripts

Hermes Brain users can call helper scripts under `scripts/`:

- `scripts/wiki-recall.sh` -> `POST /wiki/recall`
- `scripts/wiki-search.sh` -> `POST /wiki/search`
- `scripts/wiki-ingest-source.sh` -> `POST /sources/ingest`
- `scripts/wiki-lint.sh` -> `POST /wiki/lint`
- `scripts/wiki-verify-claim.sh` -> `POST /wiki/verify-claim`

Set `HERMES_BRAIN_API_URL` to point them at a non-local Hermes Brain API. Legacy shell helpers use the `legacy-rag-` prefix and are not preferred for new Hermes workflows.

## Legacy RAG API

Default local base URL: `http://localhost:9715` when running the legacy RAG service.

Protected endpoints require `Authorization: Bearer <RAG_API_KEY>`.

Admin endpoints additionally require `x-admin-token: <RAG_ADMIN_TOKEN>`.

The legacy RAG API is retained for compatibility with older Qdrant/Redis project RAG workflows. Prefer the Hermes Brain API for new Hermes Agent memory integration.

### GET /v1/health

Returns legacy service status.

### POST /v1/index/workspace

Queues a workspace indexing job.

### POST /v1/rag/search

Searches project context with role-policy validation.

### POST /v1/rag/context-pack

Builds a task-oriented context pack.

### POST /v1/translate/vi-to-en

Normalizes Vietnamese technical text into English while preserving configured terms.

### Admin endpoints

Admin endpoints live under `/v1/admin` and are intended for Admin CMS/server-side compatibility use only.

#### Authentication headers

```http
Authorization: Bearer <RAG_API_KEY>
x-admin-token: <RAG_ADMIN_TOKEN>
```

Do not expose either value to browsers or logs. Admin responses mask sensitive URLs/tokens where configuration values are returned.

#### GET /v1/admin/integrations

Returns integration status and non-secret runtime configuration for Qdrant, Redis, API version, active policy config paths, and enabled features.

```bash
curl -s http://localhost:9715/v1/admin/integrations \
  -H "Authorization: Bearer $RAG_API_KEY" \
  -H "x-admin-token: $RAG_ADMIN_TOKEN"
```

Example response:

```json
{
  "api": {
    "version": "0.1.0"
  },
  "qdrant": {
    "url": "http://qdrant:6333",
    "collection": "hermes_rag_chunks",
    "status": "ok",
    "count": 128
  },
  "redis": {
    "url": "redis://:***@redis:6379/0",
    "status": "ok",
    "queue_length": 0
  },
  "active_config_paths": {
    "role_policy": "/config/shared/role-policy.yml",
    "source_policy": "/config/legacy-rag/source-policy.yml",
    "chunking_policy": "/config/legacy-rag/chunking-policy.yml"
  },
  "enabled_features": {
    "translation": true,
    "caching": true,
    "metrics": true,
    "rate_limit": true
  }
}
```

`count` and `queue_length` may be `null` when the corresponding backend is unavailable. A missing or unresolved config file is returned as `null`.
