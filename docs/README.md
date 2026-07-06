# Documentation Index

This is the main entrypoint for technical documentation in the Hermes Brain repository. Use it to find the right runtime, API, architecture, legacy compatibility, or wiki knowledge document for your role.

## Documentation types

### Runtime docs

Deployment, local Compose, operational state, and backup/restore guidance:

- [Deployment](DEPLOYMENT.md) — Docker Compose startup and deployment validation.
- [Redis Runtime State](REDIS_RUNTIME_STATE.md) — Redis key classes, TTL expectations, and rules for runtime-only state.
- [Qdrant Backup/Restore](QDRANT_BACKUP_RESTORE.md) — Legacy Qdrant volume backup and restore procedures.

### API docs

Endpoint references and integration surfaces:

- [API](API.md) — Hermes Brain API endpoint reference plus legacy `/v1` compatibility API notes.
- [Hermes Brain Integration](HERMES_BRAIN_INTEGRATION.md) — MCP bridge and Hermes Agent integration flow for wiki-first recall, search, lint, verification, and writeback.

### Architecture docs

System boundaries, storage model, and memory layer design:

- [Architecture](ARCHITECTURE.md) — Product boundaries across Hermes Brain API, Admin CMS, wiki, legacy RAG, Qdrant, and Redis.
- [Hermes Brain Metadata Schema](HERMES_BRAIN_METADATA_SCHEMA.md) — PostgreSQL metadata/audit model and long-term memory storage responsibilities.
- [Redis Runtime State](REDIS_RUNTIME_STATE.md) — Runtime-state architecture rules for Redis.

### Legacy docs

Compatibility and decommissioning material for the older Qdrant/Redis RAG stack:

- [Legacy Hermes Multi-Agent RAG Qdrant/Redis](HERMES_MULTI_AGENT_RAG_QDRANT_REDIS.md) — Original multi-agent RAG design retained for compatibility context.
- [Legacy RAG Decommission Checklist](RAG_DECOMMISSION_CHECKLIST.md) — Migration checklist for retiring legacy RAG services.
- [Qdrant Backup/Restore](QDRANT_BACKUP_RESTORE.md) — Backup/restore runbook for the legacy Qdrant index volume.

### Wiki knowledge

Durable project knowledge lives in the Git-native Hermes Brain wiki:

- [Hermes Brain wiki index](../hermes-brain/index.md) — Start here for compiled role, module, architecture, decision, and runbook knowledge.

## Role-based entrypoints

### Backend developer

- [API](API.md) for endpoint contracts, auth headers, and request/response examples.
- [Hermes Brain Integration](HERMES_BRAIN_INTEGRATION.md) for MCP bridge behavior and wiki-first workflows.
- [Hermes Brain Metadata Schema](HERMES_BRAIN_METADATA_SCHEMA.md) for PostgreSQL metadata, audit, verification, and patch proposal tables.
- [Architecture](ARCHITECTURE.md) for service boundaries and ownership.
- [Hermes Brain wiki index](../hermes-brain/index.md) for durable implementation knowledge and runbooks.

### Frontend/admin CMS developer

- [Architecture](ARCHITECTURE.md) for the Admin CMS product boundary and API dependencies.
- [API](API.md) for Hermes Brain API endpoints used by UI workflows.
- [Hermes Brain Integration](HERMES_BRAIN_INTEGRATION.md) for recall, search, page read, lint, verification, and writeback concepts.
- [Hermes Brain wiki index](../hermes-brain/index.md) for role and module context.

### DevOps/operator

- [Deployment](DEPLOYMENT.md) for Compose startup and deployment validation.
- [Redis Runtime State](REDIS_RUNTIME_STATE.md) for runtime state, TTL, queues, locks, and cache expectations.
- [Qdrant Backup/Restore](QDRANT_BACKUP_RESTORE.md) for legacy Qdrant backup and restore.
- [Legacy RAG Decommission Checklist](RAG_DECOMMISSION_CHECKLIST.md) for cutover, rollback, and service retirement planning.
- [Architecture](ARCHITECTURE.md) for service boundaries and storage responsibilities.

### QA/tester

- [API](API.md) for endpoint behavior and examples to validate.
- [Hermes Brain Integration](HERMES_BRAIN_INTEGRATION.md) for expected wiki-first workflows.
- [Deployment](DEPLOYMENT.md) for local runtime setup before manual or integration testing.
- [Legacy RAG Decommission Checklist](RAG_DECOMMISSION_CHECKLIST.md) for migration acceptance checks.
- [Hermes Brain wiki index](../hermes-brain/index.md) for test context and runbooks.

### Product/project coordinator

- [Architecture](ARCHITECTURE.md) for high-level product boundaries and component responsibilities.
- [Hermes Brain Integration](HERMES_BRAIN_INTEGRATION.md) for the project-memory workflow and agent-facing capabilities.
- [Legacy RAG Decommission Checklist](RAG_DECOMMISSION_CHECKLIST.md) for migration status, ownership, and cutover tracking.
- [Hermes Brain wiki index](../hermes-brain/index.md) for durable project decisions, roles, runbooks, and reusable knowledge.
