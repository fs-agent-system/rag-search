#!/usr/bin/env bash
set -euo pipefail

PAGE_ID=${1:-}
API_URL=${HERMES_BRAIN_API_URL:-${RAG_API_URL:-http://localhost:9715}}

payload=$(python3 - "$PAGE_ID" <<'PY'
import json, sys
page_id = sys.argv[1]
body = {"page_id": page_id} if page_id else {}
print(json.dumps(body))
PY
)

curl -X POST "${API_URL%/}/wiki/lint" \
  -H 'content-type: application/json' \
  -d "$payload"
