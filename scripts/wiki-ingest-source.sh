#!/usr/bin/env bash
set -euo pipefail

SOURCE_PATH=${1:-raw/docs/hermes-brain-note.md}
CONTENT=${2:-"Source material to compile into durable wiki knowledge."}
SOURCE_TYPE=${SOURCE_TYPE:-markdown_doc}
ACTOR_ROLE=${ACTOR_ROLE:-project-coordinator}
COMPILE_MODE=${COMPILE_MODE:-update_related_pages}
API_URL=${HERMES_BRAIN_API_URL:-${RAG_API_URL:-http://localhost:9715}}

payload=$(python3 - "$SOURCE_PATH" "$CONTENT" "$SOURCE_TYPE" "$ACTOR_ROLE" "$COMPILE_MODE" <<'PY'
import json, sys
source_path, content, source_type, actor_role, compile_mode = sys.argv[1:]
print(json.dumps({
    "source_path": source_path,
    "source_type": source_type,
    "actor_role": actor_role,
    "compile_mode": compile_mode,
    "content": content,
}))
PY
)

curl -X POST "${API_URL%/}/sources/ingest" \
  -H 'content-type: application/json' \
  -d "$payload"
