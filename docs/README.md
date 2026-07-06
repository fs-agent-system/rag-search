# Hermes Brain Documentation

This is the main entrypoint for technical documentation in the Hermes Brain repository.

## Core docs

- [API](API.md) — Hermes Brain API endpoint reference.
- [Architecture](ARCHITECTURE.md) — product boundaries across Hermes Brain API, Admin CMS, MCP bridge, wiki, and PostgreSQL.
- [Deployment](DEPLOYMENT.md) — Docker Compose startup and validation.
- [Hermes Brain Integration](HERMES_BRAIN_INTEGRATION.md) — wiki-first integration from Hermes Agent through the MCP bridge.
- [Metadata Schema](HERMES_BRAIN_METADATA_SCHEMA.md) — PostgreSQL metadata and audit tables.

## Role entrypoints

- Technical lead: [Architecture](ARCHITECTURE.md), [API](API.md), [Hermes Brain Integration](HERMES_BRAIN_INTEGRATION.md).
- Backend: [API](API.md), [Metadata Schema](HERMES_BRAIN_METADATA_SCHEMA.md), `apps/hermes-brain-api/`.
- Frontend/Admin CMS: [API](API.md), `apps/admin-cms/`.
- DevOps: [Deployment](DEPLOYMENT.md), `docker-compose.yml`, `.env.example`.
- QA: [API](API.md), [Deployment](DEPLOYMENT.md), `apps/hermes-brain-api/tests/`.
