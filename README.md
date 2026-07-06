# Hermes Brain Agentic Wiki

Hermes Brain Agentic Wiki is the primary memory layer for Hermes Agent. It stores durable, compiled project knowledge as a Git-native Markdown wiki, exposes a FastAPI recall/search/writeback API, and uses PostgreSQL for supporting metadata and audit records.

For the full technical documentation index, including role-based entrypoints for backend, frontend/Admin CMS, DevOps, QA, and product/project coordination, see [docs/README.md](docs/README.md).

## Quick start

Create a runtime environment file from the documented template before starting containers:

```bash
cp .env.example .env
# Edit .env before exposing staging.
```

Start Hermes Brain:

```bash
docker compose --profile hermes-brain-primary up --build hermes-brain-api postgres
```

Services:

- Hermes Brain API: <http://localhost:9715>
- PostgreSQL metadata/audit database: `localhost:5432`
- Markdown wiki source of truth: [`hermes-brain/`](hermes-brain/)

## Documentation entrypoints

- [Documentation index](docs/README.md) — primary technical documentation entrypoint grouped by role and document type.
- [API reference](docs/API.md) — Hermes Brain endpoint reference.
- [Architecture](docs/ARCHITECTURE.md) — service boundaries, storage responsibilities, and memory-layer overview.
- [Deployment](docs/DEPLOYMENT.md) — Docker Compose startup and deployment validation.
- [Hermes Brain wiki](hermes-brain/index.md) — durable project knowledge, roles, decisions, modules, and runbooks.

## Storage model

- **Markdown wiki is the source of truth.** Compiled pages under `hermes-brain/wiki/` are the durable knowledge Hermes should read first and cite for project-specific answers.
- **PostgreSQL stores metadata and audit.** PostgreSQL records wiki metadata, source records, patch proposals, lint/verification records, and audit events; wiki body text remains in Markdown.

## Common checks

Validate local configuration:

```bash
docker compose config
python - <<'PY'
import yaml
for path in ['config/shared/role-policy.yml', 'config/shared/glossary.vi-en.yml']:
    with open(path, encoding='utf-8') as fh:
        yaml.safe_load(fh)
    print(path, 'ok')
PY
```

Run all tests from the repository root:

```bash
PYTHONPATH=apps/hermes-brain-api pytest
```
