# Architecture

Hermes RAG has four runtime components:

1. **RAG API** (`apps/rag-api`) exposes FastAPI endpoints for health, indexing requests, translation, search, and context packs.
2. **RAG worker** (`apps/rag-worker`) owns workspace scanning, chunking, secret filtering, and future Qdrant upserts.
3. **Qdrant** stores chunk vectors and metadata payloads in the `hermes_rag_chunks` collection.
4. **Redis** provides cache, queue, rate-limit, and indexing lock primitives.

Both API and worker mount `/config` read-only for policy files and `/workspace` read-only for source indexing.
