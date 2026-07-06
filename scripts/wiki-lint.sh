#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage: scripts/wiki-lint.sh [PAGE_ID] [--no-write-report|--write-report]

Environment:
  HERMES_BRAIN_API_URL          API base URL (default: http://localhost:9715)
  HERMES_BRAIN_WRITE_LINT_REPORT Optional default report-writing behavior (true/false)
USAGE
}

PAGE_ID=""
WRITE_REPORT="${HERMES_BRAIN_WRITE_LINT_REPORT:-}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-write-report)
      WRITE_REPORT=false
      shift
      ;;
    --write-report)
      WRITE_REPORT=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      if [[ -n "$PAGE_ID" ]]; then
        echo "Unexpected argument: $1" >&2
        usage >&2
        exit 2
      fi
      PAGE_ID="$1"
      shift
      ;;
  esac
done

API_URL=${HERMES_BRAIN_API_URL:-http://localhost:9715}

payload=$(python3 - "$PAGE_ID" "$WRITE_REPORT" <<'PY'
import json, sys
page_id = sys.argv[1]
write_report = sys.argv[2]
body = {}
if page_id:
    body["page_id"] = page_id
if write_report:
    body["write_report"] = write_report.lower() in {"1", "true", "yes", "on"}
print(json.dumps(body))
PY
)

curl -X POST "${API_URL%/}/wiki/lint" \
  -H 'content-type: application/json' \
  -d "$payload"
