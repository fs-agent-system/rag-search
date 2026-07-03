#!/usr/bin/env bash
set -euo pipefail
curl -X DELETE "${QDRANT_URL:-http://localhost:6333}/collections/${RAG_QDRANT_COLLECTION:-hermes_rag_chunks}"
