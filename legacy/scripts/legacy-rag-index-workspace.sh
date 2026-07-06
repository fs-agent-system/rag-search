#!/usr/bin/env bash
set -euo pipefail

echo "DEPRECATED: legacy RAG workspace indexing uses /v1/index/workspace. Prefer scripts/wiki-ingest-source.sh for Hermes Brain wiki-first ingestion." >&2
curl -X POST "${RAG_API_URL:-http://localhost:9715}/v1/index/workspace" \
  -H 'content-type: application/json' \
  -H "Authorization: Bearer ${RAG_API_KEY:-change-me}" \
  -d "{\"project_id\":\"${PROJECT_ID:-claw3d-hermes}\",\"workspace_id\":\"${WORKSPACE_ID:-main-workspace}\",\"workspace_path\":\"/workspace\"}"
