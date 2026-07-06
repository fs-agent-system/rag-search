# Deployment

## Docker Compose MVP

```bash
cp .env.example .env
docker compose --profile hermes-brain-primary up --build hermes-brain-api postgres
```

Ports:

- Hermes Brain API: `9715`
- PostgreSQL: `5432`
- Admin CMS, when started: `9720`

Run `docker compose config` before deployment to validate the Compose file.
