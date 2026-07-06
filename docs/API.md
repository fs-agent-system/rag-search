# API

This repository documents the Hermes Brain API: the wiki-first memory API used by Hermes Agent through the MCP bridge.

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
| `HERMES_BRAIN_ENV` | Runtime environment: `development`, `staging`, or `production`. Placeholder secrets are allowed only in `development`. |
| `HERMES_BRAIN_API_KEY` | Bearer token for protected Hermes Brain API endpoints. |
| `HERMES_BRAIN_ADMIN_TOKEN` | Admin token for write/maintenance endpoints. Use a separately generated secret from `HERMES_BRAIN_API_KEY`. |
| `HERMES_BRAIN_PATH` | Filesystem root containing Markdown wiki, sources, patch proposals, and runtime output. |
| `HERMES_BRAIN_WRITE_LINT_REPORT` | Optional default for `/wiki/lint` report file writes (`true` by default). When enabled, reports are written under `.hermes-runtime/lint-reports/`. |
| `DATABASE_URL` | Optional PostgreSQL connection string for page metadata and verification records. |

For staging and production, generate unique values before startup:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"  # HERMES_BRAIN_API_KEY
python -c "import secrets; print(secrets.token_urlsafe(32))"  # HERMES_BRAIN_ADMIN_TOKEN
```

If `HERMES_BRAIN_ENV` is `staging` or `production`, the API refuses to start while `HERMES_BRAIN_API_KEY=change-me` or `HERMES_BRAIN_ADMIN_TOKEN=change-me-admin`.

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
    "patch": "--- a/wiki/architecture/memory-layer.md\n+++ b/wiki/architecture/memory-layer.md\n@@\n+Prefer wiki_recall for Hermes Brain memory lookup.\n"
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
    "page_id": "architecture/memory-layer",
    "write_report": false
  }'
```

Request fields:

- `page_id` (optional): lint only the page whose stem, relative wiki path, or frontmatter id matches this value.
- `write_report` (optional): when `false`, return the lint report in the API response without writing a JSON report file. When omitted, the API uses `HERMES_BRAIN_WRITE_LINT_REPORT`, which defaults to `true`.

When report writing is enabled, the API stores JSON reports under `.hermes-runtime/lint-reports/` relative to `HERMES_BRAIN_PATH` and returns that relative path as `report_path`. To lint all pages, send `{}`.

### POST /wiki/verify-claim

Checks a claim against compiled wiki evidence. In the current MVP, verification is a compiled-wiki fallback only: it does not fetch raw sources, run vector retrieval, or contact external fact-checking systems. A claim is returned as `supported` only when the top compiled page is high confidence and includes an exact or strong evidence excerpt match for the claim. If the compiled wiki has a page but the evidence is weak, indirect, stale-looking, or lower confidence, the endpoint returns `needs_review` so a human or stronger verification pipeline can inspect raw sources. When metadata storage is enabled, verification records include the compiled wiki page path (or source reference when available) plus a hash of the matched excerpt rather than storing the full excerpt.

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

## Wiki-first shell scripts

Hermes Brain users can call helper scripts under `scripts/`:

- `scripts/wiki-recall.sh` -> `POST /wiki/recall`
- `scripts/wiki-search.sh` -> `POST /wiki/search`
- `scripts/wiki-ingest-source.sh` -> `POST /sources/ingest`
- `scripts/wiki-lint.sh [PAGE_ID] [--no-write-report|--write-report]` -> `POST /wiki/lint`
- `scripts/wiki-verify-claim.sh` -> `POST /wiki/verify-claim`

Set `HERMES_BRAIN_API_URL` to point them at a non-local Hermes Brain API. For linting, pass `--no-write-report` to return the report without persisting it, or set `HERMES_BRAIN_WRITE_LINT_REPORT=false` before running `scripts/wiki-lint.sh`.
