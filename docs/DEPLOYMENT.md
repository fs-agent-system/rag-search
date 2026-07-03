# Deployment

## Docker Compose MVP

```bash
cp .env.example .env
docker compose up --build
```

Ports:

- Qdrant: `6333`
- Redis: `6379`
- RAG API: `9715`

Run `docker compose config` before deployment to validate the Compose file.
