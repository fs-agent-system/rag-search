#!/usr/bin/env bash
set -euo pipefail

echo "DEPRECATED: legacy RAG search uses /v1/rag/search. Prefer scripts/wiki-recall.sh or scripts/wiki-search.sh for Hermes Brain wiki-first recall." >&2
QUERY=${1:-"Tìm kiến trúc RAG"}
curl -X POST "${RAG_API_URL:-http://localhost:9715}/v1/rag/search" \
  -H 'content-type: application/json' \
  -H "Authorization: Bearer ${RAG_API_KEY:-change-me}" \
  -d "{\"project_id\":\"${PROJECT_ID:-claw3d-hermes}\",\"workspace_id\":\"${WORKSPACE_ID:-main-workspace}\",\"role\":\"technical-lead\",\"query\":\"$QUERY\"}"
