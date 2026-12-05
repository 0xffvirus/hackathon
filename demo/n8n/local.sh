#!/usr/bin/env bash
# Run the recon workflow in a local n8n (Docker) for rehearsal.
# Uses N8N_SECRET from ../.env. Prints the base URL to put in .env.
#   ./local.sh        start (or restart) and import
#   ./local.sh stop   remove the container
set -euo pipefail
cd "$(dirname "$0")"
NAME=recon-n8n
PORT=${N8N_PORT:-5678}

if [[ "${1:-}" == "stop" ]]; then
  docker rm -f "$NAME" >/dev/null && echo "stopped $NAME"
  exit 0
fi

SECRET=$(grep -E '^(export +)?N8N_SECRET=' ../.env 2>/dev/null | head -1 | cut -d= -f2- | sed -E "s/^[[:space:]]*['\"]?//; s/['\"]?[[:space:]]*$//" || true)
if [[ -z "$SECRET" ]]; then
  echo "Set N8N_SECRET in demo/.env first (copy .env.example)." >&2
  exit 1
fi

docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" -p "127.0.0.1:$PORT:5678" \
  -e N8N_SECURE_COOKIE=false -e WEBHOOK_URL="http://localhost:$PORT/" \
  -e N8N_DIAGNOSTICS_ENABLED=false n8nio/n8n:latest >/dev/null

wait_ready() {
  for _ in $(seq 1 90); do
    curl -sf "http://localhost:$PORT/healthz/readiness" >/dev/null && return 0
    sleep 1
  done
  echo "n8n did not become ready" >&2
  exit 1
}
wait_ready

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
python3 - "$SECRET" > "$TMP/cred.json" <<'EOF'
import json, sys
print(json.dumps([{"id": "ReconSecretCred1", "name": "Recon secret", "type": "httpHeaderAuth",
                   "data": {"name": "X-Recon-Secret", "value": sys.argv[1]}}]))
EOF
docker cp "$TMP/cred.json" "$NAME:/tmp/cred.json" >/dev/null
docker cp recon-answers.workflow.json "$NAME:/tmp/wf.json" >/dev/null
docker exec "$NAME" n8n import:credentials --input=/tmp/cred.json >/dev/null
docker exec "$NAME" n8n import:workflow --input=/tmp/wf.json >/dev/null
docker exec "$NAME" n8n publish:workflow --id=ReconAnswersWf01 >/dev/null
docker exec "$NAME" rm -f /tmp/cred.json
docker restart "$NAME" >/dev/null
wait_ready

code=$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:$PORT/webhook/recon/answers" -H "X-Recon-Secret: $SECRET")
if [[ "$code" != "200" ]]; then
  echo "workflow not answering (HTTP $code); see: docker logs $NAME" >&2
  exit 1
fi
echo "n8n ready: N8N_BASE_URL=http://localhost:$PORT  (editor: http://localhost:$PORT)"
