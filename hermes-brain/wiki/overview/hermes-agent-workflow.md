---
id: overview-hermes-agent-workflow
title: "Overview: Hermes Agent Workflow"
type: overview
status: active
owner: project-coordinator
source_refs:
  - HERMES_AGENTIC_WIKI_IMPLEMENTATION_PLAN.md
  - hermes-brain/SCHEMA.md
  - hermes-brain/index.md
related_pages:
  - "[[architecture/memory-layer]]"
  - "[[decisions/ADR-0001-agentic-wiki-memory-layer]]"
  - "[[runbooks/github-issue-handoff]]"
confidence: high
created_at: 2026-07-05
updated_at: 2026-07-05
last_verified: 2026-07-05
---
# Overview: Hermes Agent Workflow

## Summary

Hermes Agent Workflow is the role-aware operating model for using Hermes Brain as durable project memory. Agents start from the compiled wiki, not raw retrieval, because compiled Markdown pages are the source of truth for reusable project knowledge. RAG, vector search, and raw source lookup are secondary attention mechanisms used only to find candidate wiki pages, verify low-confidence knowledge, or bridge sources that have not yet been compiled.

## Scope

This overview covers the memory-first workflow for all Hermes roles, including coordination, architecture, implementation, operations, QA, design, and account-facing summaries. It does not replace role pages or runbooks; it links to them as executable guidance.

## Key Pages

- [[architecture/memory-layer]] defines the source-of-truth memory architecture.
- [[decisions/ADR-0001-agentic-wiki-memory-layer]] records the accepted decision to use Agentic Wiki first.
- [[runbooks/setup-hermes-agent]] starts a role-aware Hermes session.
- [[runbooks/github-issue-handoff]] turns issue context into wiki-backed agent work.

## Current State

The workflow is active: read `index.md`, open relevant compiled wiki pages, check status, confidence, and last verification date, then answer or act from compiled knowledge. Raw sources and vector retrieval remain available only as support paths, never as the primary long-term memory.

## Open Questions

- Which additional module pages should be compiled next?
- Which low-confidence pages need raw-source verification before they can become high confidence?
