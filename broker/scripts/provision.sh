#!/usr/bin/env bash
# End-to-end demo for spec 001: PUT an instance and poll last_operation to succeeded.
# Exits 0 on success, 1 otherwise. See spec 001 §Testing & Acceptance Criteria.
set -euo pipefail

INSTANCE_ID="${1:-i1}"
BROKER_URL="${BROKER_URL:-http://localhost:8000}"
USER="${BROKER_USER:-broker}"
PASS="${BROKER_PASS:-broker}"
API_VERSION="${API_VERSION:-2.16}"
TIMEOUT_SECS="${TIMEOUT_SECS:-30}"

header_api=( -H "X-Broker-API-Version: ${API_VERSION}" )

body=$(cat <<EOF
{
  "service_id": "lb-service",
  "plan_id": "standard",
  "organization_guid": "org-1",
  "space_guid": "space-1",
  "parameters": {
    "domains": ["app.example.test"],
    "upstream": { "host": "backend", "port": 8080 },
    "routes": [{ "match_prefix": "/", "cluster": "app-cluster" }]
  }
}
EOF
)

echo ">> PUT  /v2/service_instances/${INSTANCE_ID}"
response=$(
  curl -sS -u "${USER}:${PASS}" "${header_api[@]}" \
    -H "Content-Type: application/json" \
    -X PUT "${BROKER_URL}/v2/service_instances/${INSTANCE_ID}?accepts_incomplete=true" \
    -d "${body}"
)
echo "   response: ${response}"

op_id=$(printf '%s' "${response}" | sed -n 's/.*"operation":[[:space:]]*"\([^"]*\)".*/\1/p')
if [ -z "${op_id}" ]; then
  echo "!! no operation id returned; instance may already exist (200 idempotent)"
  echo "   proceeding to poll without operation filter"
fi

echo ">> POLL /v2/service_instances/${INSTANCE_ID}/last_operation"
deadline=$(( $(date +%s) + TIMEOUT_SECS ))
while [ "$(date +%s)" -lt "${deadline}" ]; do
  url="${BROKER_URL}/v2/service_instances/${INSTANCE_ID}/last_operation"
  [ -n "${op_id}" ] && url="${url}?operation=${op_id}"
  poll=$(curl -sS -u "${USER}:${PASS}" "${header_api[@]}" "${url}")
  state=$(printf '%s' "${poll}" | sed -n 's/.*"state":[[:space:]]*"\([^"]*\)".*/\1/p')
  echo "   state=${state:-<empty>} :: ${poll}"
  case "${state}" in
    succeeded) echo ">> OK"; exit 0 ;;
    failed)    echo "!! provisioning failed"; exit 1 ;;
  esac
  sleep 1
done

echo "!! timed out after ${TIMEOUT_SECS}s waiting for succeeded"
exit 1
