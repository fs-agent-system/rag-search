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
