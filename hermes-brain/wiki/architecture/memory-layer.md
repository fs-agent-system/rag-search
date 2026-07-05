---
id: architecture-memory-layer
title: "Architecture: Hermes Memory Layer"
type: architecture
status: active
owner: technical-lead
source_refs:
  - HERMES_AGENTIC_WIKI_IMPLEMENTATION_PLAN.md
  - hermes-brain/SCHEMA.md
  - hermes-brain/index.md
  - docs/HERMES_BRAIN_METADATA_SCHEMA.md
related_pages:
  - "[[overview/hermes-agent-workflow]]"
  - "[[decisions/ADR-0001-agentic-wiki-memory-layer]]"
  - "[[runbooks/ingest-new-source]]"
  - "[[runbooks/run-wiki-lint]]"
confidence: high
created_at: 2026-07-05
updated_at: 2026-07-05
last_verified: 2026-07-05
---
# Architecture: Hermes Memory Layer

## Context

Hermes Brain stores durable operational knowledge as compiled Markdown wiki pages with schema-checked YAML frontmatter. These pages are the primary memory surface for agents. Raw documents, Qdrant/vector indexes, Redis runtime state, and PostgreSQL metadata support recall, verification, and audit, but they do not replace the compiled wiki as the source of truth.

## Components

- `hermes-brain/index.md`: navigation entry point for agents.
- `hermes-brain/wiki/`: compiled knowledge pages organized by type.
- `hermes-brain/SCHEMA.md`: required frontmatter, allowed types, and section conventions.
- Raw source documents: evidence used during ingest or verification.
- Optional vector/RAG layer: secondary attention over compiled pages or a migration fallback for uncompiled sources.
- Metadata store: page/source/audit metadata while Markdown remains authoritative.

## Data Flow

1. A user or agent asks a project question.
2. Hermes reads the index and selects relevant compiled wiki pages.
3. Hermes checks page status, confidence, and `last_verified`.
4. Hermes answers from compiled wiki knowledge.
5. Hermes uses RAG/vector or raw sources only when the wiki page is absent, stale, low confidence, or explicitly challenged.
6. Reusable findings are written back as new or updated compiled pages.

## Interfaces

- Wiki read interface for page recall and direct page reads.
- Wiki ingest interface for converting sources into compiled pages.
- Wiki lint interface for schema, link, and safety checks.
- Optional semantic search interface for finding related pages without making vectors authoritative.

## Constraints

- Compiled wiki pages are the source of truth.
- RAG/vector retrieval is secondary attention or migration fallback only.
- Secrets and credentials must never be ingested.
- Page frontmatter must follow `SCHEMA.md`.
- Role permissions determine what pages or source classes an agent may use.

## Failure Modes

- Missing compiled page: fall back to raw-source migration, then create a page.
- Stale page: verify against source before acting.
- Broken wiki links: run lint and update related pages.
- Vector result conflicts with wiki: trust the compiled wiki until verified and patched.

## Related Decisions

- [[decisions/ADR-0001-agentic-wiki-memory-layer]]
