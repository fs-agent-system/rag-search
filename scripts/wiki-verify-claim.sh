#!/usr/bin/env bash
set -euo pipefail

CLAIM=${1:-"Hermes Brain treats Markdown wiki pages as the source of truth."}
MAX_PAGES=${MAX_PAGES:-5}
API_URL=${HERMES_BRAIN_API_URL:-${RAG_API_URL:-http://localhost:9715}}

payload=$(python3 - "$CLAIM" "$MAX_PAGES" <<'PY'
import json, sys
claim, max_pages = sys.argv[1:]
print(json.dumps({"claim": claim, "max_pages": int(max_pages)}))
PY
)

curl -X POST "${API_URL%/}/wiki/verify-claim" \
  -H 'content-type: application/json' \
  -d "$payload"
