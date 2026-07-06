#!/usr/bin/env bash
set -euo pipefail

QUERY=${1:-"PostgreSQL metadata wiki audit"}
MAX_PAGES=${MAX_PAGES:-10}
API_URL=${HERMES_BRAIN_API_URL:-http://localhost:9715}

payload=$(python3 - "$QUERY" "$MAX_PAGES" <<'PY'
import json, sys
query, max_pages = sys.argv[1:]
print(json.dumps({"query": query, "max_pages": int(max_pages)}))
PY
)

curl -X POST "${API_URL%/}/wiki/search" \
  -H 'content-type: application/json' \
  -d "$payload"
