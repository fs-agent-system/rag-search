---
id: modules/wiki-mcp-bridge
title: "Module: Wiki MCP Bridge"
type: module
status: draft
owner: developer-backend
project: hermes-agent-workflow
source_refs:
  - README.md
  - apps/mcp-rag-bridge/package.json
related_pages:
  - "[[architecture/memory-layer]]"
  - "[[decisions/ADR-0001-agentic-wiki-memory-layer]]"
  - "[[modules/hermes-brain-api]]"
  - "[[runbooks/query-hermes-brain]]"
confidence: medium
created_at: 2026-07-06
updated_at: 2026-07-06
last_verified: 2026-07-06
tags:
  - mcp
  - bridge
  - wiki-first
---

# Module: Wiki MCP Bridge

## Purpose

Wiki MCP Bridge is the planned tool-facing adapter that lets Hermes agents use Agentic Wiki workflows through MCP-style tools instead of calling raw HTTP endpoints manually.

## Responsibilities

- Prefer compiled wiki recall before raw source retrieval.
- Map agent tool calls to Hermes Brain API endpoints such as recall, page read, source ingest, lint, and claim verification.
- Preserve the wiki-first operating rule from `hermes-brain/AGENTS.md` for tool users.
- Provide a compatibility path while legacy RAG bridge code is still present.

## Non-responsibilities

- It is not the durable knowledge store.
- It should not bypass wiki lint, secret checks, or patch proposal review.
- It should not treat Qdrant or Redis as canonical memory.

## Interfaces

- MCP tools such as `wiki_recall`, `wiki_read_page`, `wiki_ingest_source`, and related wiki maintenance actions.
- Hermes Brain API at `HERMES_BRAIN_API_URL`, falling back to the documented local API URL when configured by helper scripts.

## Data Model

The bridge should pass through compiled wiki page summaries, full page records, source ingestion IDs, lint reports, and verification verdicts from Hermes Brain API without creating a second source of truth.

## Dependencies

- Hermes Brain API.
- MCP bridge runtime under `apps/mcp-rag-bridge/`.
- Agentic Wiki Markdown pages under `hermes-brain/wiki/`.

## Failure Modes

- If Hermes Brain API is unavailable, the bridge cannot provide authoritative wiki recall.
- If a tool falls back to legacy RAG before reading compiled pages, it violates the wiki-first query rule.
- If write-back flows skip patch proposals, page changes can become unaudited.

## Related Pages

- [[architecture/memory-layer]]
- [[decisions/ADR-0001-agentic-wiki-memory-layer]]
- [[modules/hermes-brain-api]]
- [[runbooks/query-hermes-brain]]
