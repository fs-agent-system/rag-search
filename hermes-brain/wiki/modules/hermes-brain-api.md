---
id: modules/hermes-brain-api
title: "Module: Hermes Brain API"
type: module
status: active
owner: developer-backend
project: hermes-agent-workflow
source_refs:
  - README.md
  - apps/hermes-brain-api/hermes_brain_api/main.py
  - apps/hermes-brain-api/hermes_brain_api/wiki_store.py
related_pages:
  - "[[architecture/memory-layer]]"
  - "[[decisions/ADR-0001-agentic-wiki-memory-layer]]"
  - "[[runbooks/query-hermes-brain]]"
  - "[[runbooks/ingest-new-source]]"
confidence: high
created_at: 2026-07-06
updated_at: 2026-07-06
last_verified: 2026-07-06
tags:
  - api
  - memory
  - wiki-first
---

# Module: Hermes Brain API

## Purpose

Hermes Brain API exposes the Agentic Wiki memory layer over HTTP so Hermes roles and tools can recall, search, inspect, lint, verify, ingest, and propose updates to compiled wiki knowledge.

## Responsibilities

- Serve `/health` for process health.
- Serve wiki-first read endpoints: `/wiki/recall`, `/wiki/search`, and `/wiki/page/{page_id}`.
- Serve guarded write and maintenance endpoints: `/sources/ingest`, `/wiki/propose-patch`, and `/wiki/lint`.
- Check claims against compiled wiki evidence through `/wiki/verify-claim`.
- Keep Markdown wiki pages as the source of truth while syncing metadata and audit records to PostgreSQL when configured.

## Non-responsibilities

- It does not make vector chunks canonical project knowledge.
- It does not silently rewrite compiled wiki pages during patch proposal.
- It does not ingest likely secret material when secret scanning is enabled.

## Interfaces

- HTTP API on port `9715`.
- Markdown files under `hermes-brain/wiki/` and append-only ingestion records under `hermes-brain/raw/ingested/`.
- PostgreSQL metadata tables for page metadata, sources, patch proposals, audit events, and verification records.

## Data Model

Compiled page body text remains in Markdown. API response models expose page IDs, paths, titles, summaries, confidence, verification date, frontmatter, and body content where needed.

## Dependencies

- FastAPI runtime.
- Hermes Brain Markdown directory tree.
- Optional PostgreSQL metadata database.

## Failure Modes

- Missing or invalid API keys block protected read endpoints.
- Missing admin token blocks ingest, patch proposal, and lint operations.
- Broken wiki links or invalid frontmatter make `/wiki/lint` return warning or error status.
- Missing PostgreSQL connectivity can prevent metadata sync if startup DB initialization is enabled.

## Related Pages

- [[architecture/memory-layer]]
- [[decisions/ADR-0001-agentic-wiki-memory-layer]]
- [[runbooks/query-hermes-brain]]
- [[runbooks/ingest-new-source]]
