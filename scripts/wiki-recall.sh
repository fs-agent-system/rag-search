#!/usr/bin/env bash
set -euo pipefail

QUERY=${1:-"How does Hermes Brain store durable knowledge?"}
ROLE=${ROLE:-technical-lead}
PROJECT=${PROJECT:-hermes-agent-workflow}
MAX_PAGES=${MAX_PAGES:-5}
VERIFY=${VERIFY:-false}
API_URL=${HERMES_BRAIN_API_URL:-${RAG_API_URL:-http://localhost:9715}}

payload=$(python3 - "$QUERY" "$ROLE" "$PROJECT" "$MAX_PAGES" "$VERIFY" <<'PY'
import json, sys
query, role, project, max_pages, verify = sys.argv[1:]
print(json.dumps({
    "query": query,
    "role": role,
    "project": project,
    "max_pages": int(max_pages),
    "verify": verify.lower() == "true",
}))
PY
)

curl -X POST "${API_URL%/}/wiki/recall" \
  -H 'content-type: application/json' \
  -d "$payload"
