#!/usr/bin/env bash
set -euo pipefail

echo "DEPRECATED: legacy RAG Qdrant reset targets the old vector collection. Hermes Brain treats the Markdown wiki as source of truth." >&2
curl -X DELETE "${QDRANT_URL:-http://localhost:6333}/collections/${RAG_QDRANT_COLLECTION:-hermes_rag_chunks}"
