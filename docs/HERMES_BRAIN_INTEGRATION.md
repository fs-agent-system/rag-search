# Hermes Brain Integration

This document describes the wiki-first integration path from a Hermes Agent through the MCP bridge to the Hermes Brain API, with Markdown wiki files as the source of truth and PostgreSQL as optional metadata/audit storage.

## Architecture overview

```text
Hermes Agent
  │
  │ MCP tools: wiki_recall, wiki_context_pack, wiki_read_page, ...
  ▼
MCP bridge (apps/mcp-rag-bridge)
  │
  │ HTTP + bearer/admin headers
  ▼
Hermes Brain API (apps/hermes-brain-api)
  │
  ├─ reads/writes Markdown wiki and source files under HERMES_BRAIN_PATH
  │   ├─ wiki/             compiled pages used for recall/search/read
  │   ├─ sources/          ingested raw source material
  │   ├─ patches/          proposed wiki write-backs awaiting review
  │   └─ lint/reports/     JSON lint reports
  │
  └─ optionally stores metadata and audit rows in PostgreSQL via DATABASE_URL
```

## Component responsibilities

### Hermes Agent

Hermes should treat Hermes Brain as the primary project memory. For tasks that need project context, the agent should call the wiki-first MCP tools before falling back to legacy RAG flows.

Recommended priority:

1. `wiki_recall` for question answering and task-specific memory retrieval.
2. `wiki_context_pack` for multi-step implementation, planning, incident response, release work, or broad context gathering.
3. `wiki_read_page` when a returned `page_id` should be read in full.
4. `wiki_search`, `wiki_verify_claim`, `wiki_lint`, `wiki_ingest_source`, and `wiki_propose_patch` for supporting workflows.

The `project_rag_*` MCP tools are deprecated aliases only. New Hermes prompts and profiles should not prefer them.

### MCP bridge

The MCP bridge exposes Hermes Brain tools to the agent and translates tool input into HTTP calls against the API. It defaults to `http://hermes-brain-api:9715` unless `HERMES_BRAIN_API_URL` is set.

The bridge sends:

- `Authorization: Bearer <HERMES_BRAIN_API_KEY>` for protected read/verification endpoints.
- `x-admin-token: <HERMES_BRAIN_ADMIN_TOKEN>` for admin/write endpoints such as ingest, lint, and patch proposal.

### Hermes Brain API

The API is the boundary around compiled wiki memory. It provides:

- Recall and search over compiled Markdown pages.
- Page reads by `page_id`.
- Source ingestion into raw source storage.
- Patch proposals instead of direct agent writes to compiled wiki pages.
- Wiki lint and claim verification workflows.
- Startup metadata sync into PostgreSQL when `DATABASE_URL` is configured.

### Markdown wiki

The Markdown wiki under `HERMES_BRAIN_PATH` is the canonical knowledge base. Compiled pages in `wiki/` should contain durable, reusable knowledge with frontmatter such as title, status, confidence, owner role, and verification metadata. Agents should propose patches rather than directly mutating compiled pages during normal operation.

### PostgreSQL metadata

PostgreSQL is optional but recommended for production. When `DATABASE_URL` is set, the Hermes Brain API initializes the metadata schema and records page metadata and verification events. Markdown remains the source of truth; PostgreSQL supports querying, auditability, dashboards, and operational checks.

## Environment variables

| Variable | Used by | Purpose |
| --- | --- | --- |
| `HERMES_BRAIN_API_URL` | MCP bridge, helper scripts, Admin CMS | Base URL for Hermes Brain API, for example `http://hermes-brain-api:9715` or `http://localhost:9715`. |
| `HERMES_BRAIN_API_KEY` | Hermes Brain API clients | Bearer token for protected read and verification endpoints. |
| `HERMES_BRAIN_ADMIN_TOKEN` | Hermes Brain API clients | Admin token for source ingestion, patch proposal, and wiki lint workflows. |
| `HERMES_BRAIN_PATH` | Hermes Brain API | Filesystem root for Markdown wiki, sources, patches, and lint reports. |
| `DATABASE_URL` | Hermes Brain API | Optional PostgreSQL connection string for metadata and verification records. |

## MCP configuration for Hermes

Example MCP server configuration:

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

Hermes prompt guidance should prefer these tools in order:

1. `wiki_recall`
2. `wiki_context_pack`
3. `wiki_read_page`

Use `wiki_search` for discovery, `wiki_verify_claim` before asserting uncertain facts, `wiki_lint` for maintenance checks, `wiki_ingest_source` to add source material, and `wiki_propose_patch` for reviewed write-back.

Deprecated aliases are still exposed for migration only:

- `project_rag_search` -> `wiki_search`
- `project_rag_recall` -> `wiki_recall`
- `project_rag_context_pack` -> `wiki_context_pack`

Do not add new Hermes configuration that prefers `project_rag_*` names.

## End-to-end flow

1. Hermes receives a task and calls `wiki_recall` or `wiki_context_pack` through MCP.
2. The MCP bridge validates input and calls the matching Hermes Brain API endpoint.
3. The API reads compiled Markdown pages from `HERMES_BRAIN_PATH/wiki` and returns summaries or full page content.
4. Hermes uses returned page IDs to call `wiki_read_page` when full context is needed.
5. If Hermes discovers reusable knowledge, it calls `wiki_propose_patch` instead of editing compiled wiki directly.
6. Maintainers review patch proposals and update Markdown wiki pages.
7. On API startup, and during API workflows, PostgreSQL metadata is synced or updated when `DATABASE_URL` is configured.
