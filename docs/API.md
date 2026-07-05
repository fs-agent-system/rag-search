# API

Base URL: `http://localhost:9715`.

Protected endpoints require `Authorization: Bearer <RAG_API_KEY>`.

Admin endpoints additionally require `x-admin-token: <RAG_ADMIN_TOKEN>`.

## GET /v1/health

Returns service status.

## POST /v1/index/workspace

Queues a workspace indexing job.

## POST /v1/rag/search

Searches project context with role-policy validation.

## POST /v1/rag/context-pack

Builds a task-oriented context pack.

## POST /v1/translate/vi-to-en

Normalizes Vietnamese technical text into English while preserving configured terms.

## Admin endpoints

Admin endpoints live under `/v1/admin` and are intended for Admin CMS/server-side use only.

### Authentication headers

```http
Authorization: Bearer <RAG_API_KEY>
x-admin-token: <RAG_ADMIN_TOKEN>
```

Do not expose either value to browsers or logs. Admin responses mask sensitive URLs/tokens where configuration values are returned.

### GET /v1/admin/integrations

Returns integration status and non-secret runtime configuration for Qdrant, Redis, API version, active policy config paths, and enabled features.

#### Request

```bash
curl -s http://localhost:9715/v1/admin/integrations \
  -H "Authorization: Bearer $RAG_API_KEY" \
  -H "x-admin-token: $RAG_ADMIN_TOKEN"
```

#### Response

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
    "role_policy": "/config/role-policy.yml",
    "source_policy": "/config/source-policy.yml",
    "chunking_policy": "/config/chunking-policy.yml"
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


## Wiki-first shell scripts

Hermes Brain users should call the helper scripts under `scripts/` for wiki-first workflows:

- `scripts/wiki-recall.sh` -> `POST /wiki/recall`
- `scripts/wiki-search.sh` -> `POST /wiki/search`
- `scripts/wiki-ingest-source.sh` -> `POST /sources/ingest`
- `scripts/wiki-lint.sh` -> `POST /wiki/lint`
- `scripts/wiki-verify-claim.sh` -> `POST /wiki/verify-claim`

Set `HERMES_BRAIN_API_URL` to point them at a non-local Hermes Brain API. The old shell helpers now use the `legacy-rag-` prefix and print deprecation warnings before calling compatibility endpoints.

## Hermes Brain MCP tools

The MCP bridge now targets `http://hermes-brain-api:9715` by default through `HERMES_BRAIN_API_URL` and exposes the required wiki-first tools from `HERMES_AGENTIC_WIKI_IMPLEMENTATION_PLAN.md` section 12:

- `wiki_recall` -> `POST /wiki/recall`
- `wiki_read_page` -> `GET /wiki/page/{page_id}`
- `wiki_search` -> `POST /wiki/search`
- `wiki_ingest_source` -> `POST /sources/ingest`
- `wiki_propose_patch` -> `POST /wiki/propose-patch`
- `wiki_write_back` -> `POST /wiki/propose-patch` as a patch-style write-back proposal
- `wiki_lint` -> `POST /wiki/lint`
- `wiki_verify_claim` -> `POST /wiki/verify-claim`
- `wiki_context_pack` -> `POST /wiki/recall` with context-pack formatting

Deprecated compatibility aliases remain available temporarily per section 20.1, but new agents should use the `wiki_*` names:

- `project_rag_search` -> `wiki_search` (deprecated)
- `project_rag_recall` -> `wiki_recall` (deprecated)
- `project_rag_context_pack` -> `wiki_context_pack` (deprecated)
