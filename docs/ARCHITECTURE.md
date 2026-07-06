# Architecture

Hermes Brain is the primary product boundary. Legacy RAG remains isolated under `legacy/` for compatibility.

1. **Hermes Brain API** (`apps/hermes-brain-api`) exposes wiki-first FastAPI endpoints and is the primary memory API.
2. **Admin CMS** (`apps/admin-cms`) provides the primary admin UI for Hermes Brain.
3. **Hermes Brain wiki** (`hermes-brain/`) stores compiled Markdown knowledge as source of truth.
4. **Legacy RAG API** (`legacy/rag-api`) exposes compatibility FastAPI endpoints for health, indexing requests, translation, wiki-first search, and context packs.
5. **Legacy RAG worker** (`legacy/rag-worker`) owns workspace scanning, secret filtering, compiled wiki page extraction, and Qdrant upserts for page summaries/sections.
6. **Qdrant** stores compiled wiki page summary/section vectors and metadata payloads in the `hermes_rag_chunks` collection as an optional secondary semantic index; raw chunk IDs are not the primary retrieval unit.
7. **Redis** provides runtime-only cache, queue, rate-limit, and indexing lock primitives; long-term memory stays in compiled wiki pages or durable metadata stores. See [Redis Runtime State](REDIS_RUNTIME_STATE.md).

Both API and worker mount `/config` read-only for policy files and `/workspace` read-only for source indexing.
