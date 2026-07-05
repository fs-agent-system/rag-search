# Hermes Brain Metadata Schema

## Current long-term RAG / memory stores

The existing RAG stack stores long-term retrieval content outside PostgreSQL:

- **Qdrant** keeps vectorized indexed chunks / page summaries for retrieval.
- **Redis** is runtime state only: queues, locks, caches, and recent context.
- **`hermes-brain/` Markdown repository** is the durable source of truth for compiled wiki knowledge.
- **Raw ingest JSONL files** under `hermes-brain/raw/ingested/` are retained for source verification.
- **Patch proposal JSON files** under `hermes-brain/proposals/` are an MVP fallback when PostgreSQL is not configured.

PostgreSQL must therefore store only metadata, status, ownership, hashes, verification records, and audit trails. The compiled Markdown wiki body remains in the wiki repository and is not duplicated into PostgreSQL.

## PostgreSQL table groups

The migration `apps/hermes-brain-api/sql/001_wiki_metadata.sql` implements the section `9.1 PostgreSQL Schema` model with the following groups:

### Source registry

- `wiki_sources`: source path, source type, hash, authority, owner, status, created / ingested timestamps.
- `wiki_page_sources`: many-to-many links between compiled wiki pages and registered sources.

### Wiki page metadata

- `wiki_pages`: file path, page type, title, status, owner role, confidence, content hash, last verification time, updated timestamp.

This table intentionally excludes the compiled Markdown body.

### Patch proposals

- `wiki_patch_proposals`: patch text, reason, status, reviewer fields, creation and review timestamps.

### Audit logs

- `wiki_audit_events`: actor role, action, optional page / source references, summary, and timestamp.

### Verification records

- `wiki_verification_records`: claim, verdict, confidence, evidence path / hash, actor role, optional page / source references, and timestamp.
- `wiki_lint_findings`: lint findings are retained as verification-adjacent quality records.

## API read behavior

Hermes Brain API reads primary page content from Markdown files in the wiki repository. PostgreSQL, when configured by `DATABASE_URL`, provides metadata overlays for page status, owner, confidence, timestamps, source registry entries, patch proposals, verification records, and audit events.
