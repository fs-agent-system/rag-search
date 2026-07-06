# Legacy Qdrant volume backup and restore notes

> **Legacy:** These procedures apply to the Qdrant index volume used by the legacy RAG compatibility stack. Hermes Brain Markdown wiki remains the durable source of truth.

The `qdrant_data` Docker volume is the durable store for the RAG index. Restarting `rag-api` or `rag-worker` does not rebuild or delete this volume; Qdrant keeps indexed points under `/qdrant/storage`.

## Backup

Stop writers before taking a filesystem backup to avoid a partial snapshot:

```bash
docker compose stop rag-worker rag-api
mkdir -p backups
docker run --rm -v rag-search_qdrant_data:/qdrant/storage:ro -v "$PWD/backups:/backup" alpine \
  tar czf /backup/qdrant-data-$(date -u +%Y%m%dT%H%M%SZ).tgz -C /qdrant/storage .
docker compose --profile legacy-rag-compat up -d qdrant redis rag-api rag-worker
```

For production platforms, prefer storage-provider snapshots of the volume while `rag-worker` is paused.

## Restore

Restoring replaces the local Qdrant volume. Verify the target environment and stop services first:

```bash
docker compose stop rag-worker rag-api qdrant
docker volume rm rag-search_qdrant_data
docker volume create rag-search_qdrant_data
docker run --rm -v rag-search_qdrant_data:/qdrant/storage -v "$PWD/backups:/backup:ro" alpine \
  tar xzf /backup/qdrant-data-YYYYMMDDTHHMMSSZ.tgz -C /qdrant/storage
docker compose --profile legacy-rag-compat up -d qdrant redis rag-api rag-worker
```

After restore, call `GET /v1/health` and run a known query. Use `POST /v1/admin/reindex-workspace` only when you intentionally want to rebuild the project index.
