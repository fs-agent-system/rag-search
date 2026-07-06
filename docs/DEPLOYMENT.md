# Deployment

## Docker Compose MVP

```bash
cp .env.example .env
# For Docker Compose, keep HERMES_BRAIN_PATH=/workspace/hermes-brain.
docker compose --profile hermes-brain-primary up --build hermes-brain-api postgres
```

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
