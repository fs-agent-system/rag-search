---
id: runbook-reset-hermes-agent-macos
title: "Runbook: Reset Hermes Agent on macOS"
type: runbook
status: active
owner: devops
source_refs:
  - HERMES_AGENTIC_WIKI_IMPLEMENTATION_PLAN.md
  - hermes-brain/SCHEMA.md
  - hermes-brain/index.md
  - docs/HERMES_BRAIN_METADATA_SCHEMA.md
related_pages:
  - "[[overview/hermes-agent-workflow]]"
  - "[[architecture/memory-layer]]"
  - "[[decisions/ADR-0001-agentic-wiki-memory-layer]]"
confidence: high
created_at: 2026-07-05
updated_at: 2026-07-05
last_verified: 2026-07-05
---
# Runbook: Reset Hermes Agent on macOS

## When to Use

Use this runbook for recovering a local macOS Hermes Agent environment when state or services are inconsistent. The runbook assumes Hermes Brain compiled wiki pages are authoritative. RAG/vector search is allowed only as secondary attention for finding relevant pages or as migration fallback for sources not yet compiled.

## Prerequisites

- Read `hermes-brain/index.md`.
- Identify the acting role and allowed page scope.
- Confirm relevant pages have acceptable `status`, `confidence`, and `last_verified`.
- Exclude secrets, credentials, tokens, private credential files, and personal sensitive data from inputs.

## Steps

1. Start with the compiled wiki pages linked from the index or related pages.
2. Read page frontmatter before relying on page content.
3. If compiled knowledge is sufficient, act from the wiki and cite the page path.
4. If knowledge is missing, stale, or low confidence, inspect raw sources only for verification or migration.
5. If vector/RAG results are used, treat them as candidate attention signals, not truth.
6. Create or update a compiled wiki page when new reusable knowledge is produced.
7. Update related page links, index entries, or log entries when the change affects navigation or history.

## Verification

- Confirm the final answer or action references compiled wiki knowledge first.
- Confirm any raw-source or vector use is documented as verification or fallback.
- Confirm required frontmatter fields remain present.
- Confirm no forbidden sensitive material was added.

## Rollback

- Revert the page edit or index change if it introduced incorrect compiled knowledge.
- Restore the prior rationale when a write-back overwrote context.
- Mark the page `stale` or lower confidence if verification cannot be completed.

## Common Errors

- Starting from raw retrieval when a compiled page exists.
- Treating vector similarity as authority.
- Forgetting to update `related_pages` after adding a page.
- Publishing operational instructions that include sensitive values.

## Related Pages

- [[overview/hermes-agent-workflow]]
- [[architecture/memory-layer]]
- [[decisions/ADR-0001-agentic-wiki-memory-layer]]
