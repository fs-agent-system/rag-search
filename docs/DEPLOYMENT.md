# Deployment

## Docker Compose MVP

```bash
cp .env.example .env
# For Docker Compose, keep HERMES_BRAIN_PATH=/workspace/hermes-brain.
# For staging/production, set HERMES_BRAIN_ENV and replace placeholder secrets before startup.
python -c "import secrets; print(secrets.token_urlsafe(32))"
python -c "import secrets; print(secrets.token_urlsafe(32))"
docker compose --profile hermes-brain-primary up --build hermes-brain-api postgres
```

Use `HERMES_BRAIN_ENV=development` only for local development. In `staging` or `production`, `HERMES_BRAIN_API_KEY=change-me` and `HERMES_BRAIN_ADMIN_TOKEN=change-me-admin` are rejected at API startup. Generate two different secrets (one API bearer token and one admin token) with `python -c "import secrets; print(secrets.token_urlsafe(32))"`, store them in the environment or secret manager for that deployment, and do not reuse values across environments.

Docker Compose mounts the repository's `./hermes-brain` directory at `/workspace/hermes-brain` inside the API container, so `HERMES_BRAIN_PATH=/workspace/hermes-brain` is the correct container path.

For a local host run from the repository root, use the host path instead:

```bash
export HERMES_BRAIN_PATH=/workspace/rag-search/hermes-brain
# Alternatively, leave HERMES_BRAIN_PATH unset; apps/hermes-brain-api/hermes_brain_api/config.py defaults to ./hermes-brain.
```

Ports:

- Hermes Brain API: `9715`
- PostgreSQL: `5432`
- Admin CMS, when started: `9720`

Run `docker compose config` before deployment to validate the Compose file.

After the API starts, verify runtime health and wiki search from your shell:

```bash
curl -s "${HERMES_BRAIN_API_URL:-http://localhost:9715}/health"

curl -s -X POST "${HERMES_BRAIN_API_URL:-http://localhost:9715}/wiki/search" \
  -H "Authorization: Bearer ${HERMES_BRAIN_API_KEY:-change-me}" \
  -H "Content-Type: application/json" \
  -d '{"query":"Hermes Brain","max_pages":5}'
```
