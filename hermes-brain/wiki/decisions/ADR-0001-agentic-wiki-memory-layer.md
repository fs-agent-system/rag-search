---
id: ADR-0001
title: "ADR-0001: Use Agentic Wiki as Hermes Memory Layer"
type: decision
status: accepted
owner: technical-lead
project: hermes-agent-workflow
related_roles:
  - technical-lead
  - developer-backend
  - devops
  - project-coordinator
source_refs:
  - HERMES_AGENTIC_WIKI_IMPLEMENTATION_PLAN.md
related_pages:
  - "[[architecture/memory-layer]]"
  - "[[modules/hermes-brain-api]]"
  - "[[modules/wiki-mcp-bridge]]"
confidence: high
created_at: 2026-07-05
updated_at: 2026-07-05
last_verified: 2026-07-05
tags:
  - memory
  - agentic-wiki
  - rag-replacement
---

# ADR-0001: Use Agentic Wiki as Hermes Memory Layer

## Status

Accepted

## Context

Hermes Agent needs durable project memory across roles, sessions, workflows, issues, errors, and decisions. A RAG-first system retrieves raw chunks for every query, forcing agents to re-synthesize knowledge repeatedly. This causes inconsistent answers, repeated analysis, and weak long-term memory.

## Decision

Hermes will use Agentic Wiki as the primary persistent memory layer.

RAG/vector search remains available only as a secondary attention mechanism over compiled wiki pages or for handling sources that have not been compiled yet.

## Rationale

Agentic Wiki allows Hermes to compile raw sources once into durable, structured, cross-linked pages. Agents can recall, refine, verify, and update knowledge over time instead of repeatedly deriving it from raw retrieval chunks.

## Consequences

Positive:

- More consistent answers across agents.
- Better long-term memory.
- Easier audit and review.
- Better workflow reuse through runbooks and skill pages.

Negative:

- Requires wiki maintenance.
- Bad compilation can preserve wrong knowledge.
- Lint and verification become mandatory.

## Implementation

- Create `hermes-brain` Git repository.
- Add `AGENTS.md`, `SCHEMA.md`, `index.md`, and `log.md`.
- Build `hermes-brain-api` on port `9715`.
- Expose MCP tools such as `wiki_recall`, `wiki_read_page`, and `wiki_ingest_source`.
- Keep compiled Markdown wiki pages as the source of truth.

## Related Pages

- [[architecture/memory-layer]]
- [[modules/hermes-brain-api]]
- [[modules/wiki-mcp-bridge]]

## Verification

Verify that Hermes Brain uses compiled wiki pages as primary memory and reserves RAG/vector search for secondary attention or uncompiled sources.
