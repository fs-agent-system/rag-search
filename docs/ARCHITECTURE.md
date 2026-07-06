# Architecture

Hermes Brain is the product boundary for project memory.

## Components

1. **Hermes Brain API** (`apps/hermes-brain-api`) exposes FastAPI endpoints for health, wiki recall, wiki search, page reads, source ingestion, patch proposals, linting, and claim verification.
2. **Admin CMS** (`apps/admin-cms`) provides a server-rendered operational interface for Hermes Brain.
3. **MCP bridge** (`apps/mcp-rag-bridge`) exposes wiki-first tools to Hermes Agent clients.
4. **Markdown wiki** (`hermes-brain/`) is the durable source of truth for compiled project knowledge.
5. **PostgreSQL** stores metadata and audit records; wiki page bodies remain in Git-native Markdown.

The legacy RAG runtime, Qdrant service, Redis service, compatibility scripts, and compatibility tests have been removed. Retrieval now uses compiled wiki pages directly.
