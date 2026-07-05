# Architecture

Hermes RAG has four runtime components:

1. **RAG API** (`apps/rag-api`) exposes FastAPI endpoints for health, indexing requests, translation, wiki-first search, and context packs.
2. **RAG worker** (`apps/rag-worker`) owns workspace scanning, secret filtering, compiled wiki page extraction, and Qdrant upserts for page summaries/sections.
3. **Qdrant** stores compiled wiki page summary/section vectors and metadata payloads in the `hermes_rag_chunks` collection as an optional secondary semantic index; raw chunk IDs are not the primary retrieval unit.
4. **Redis** provides cache, queue, rate-limit, and indexing lock primitives.

Both API and worker mount `/config` read-only for policy files and `/workspace` read-only for source indexing.
