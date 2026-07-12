#!/usr/bin/env bash
set -euo pipefail

: "${CF_API_TOKEN:?Set CF_API_TOKEN with Zone DNS edit permission}"
: "${CF_ZONE_ID:?Set CF_ZONE_ID for m-d-r-n.com}"
: "${CANTOR_DNS_CONTENT:?Set CANTOR_DNS_CONTENT to the Oracle IP or canonical target hostname}"
: "${CANTOR_DNS_TYPE:=A}"
: "${CANTOR_DNS_NAME:=cantor.m-d-r-n.com}"
: "${CANTOR_DNS_PROXIED:=true}"
: "${CANTOR_DNS_TTL:=1}"

api_base="https://api.cloudflare.com/client/v4"
auth_header="Authorization: Bearer ${CF_API_TOKEN}"
json_header="Content-Type: application/json"

existing_id="$({
  curl -fsS -X GET \
    "${api_base}/zones/${CF_ZONE_ID}/dns_records?type=${CANTOR_DNS_TYPE}&name=${CANTOR_DNS_NAME}" \
    -H "${auth_header}" \
    -H "${json_header}" || true
} | python3 -c 'import json,sys; data=json.load(sys.stdin); result=data.get("result") or []; print(result[0]["id"] if result else "")')"

payload="$({
  python3 - <<PY
import json
print(json.dumps({
    "type": "${CANTOR_DNS_TYPE}",
    "name": "${CANTOR_DNS_NAME}",
    "content": "${CANTOR_DNS_CONTENT}",
    "ttl": int("${CANTOR_DNS_TTL}"),
    "proxied": "${CANTOR_DNS_PROXIED}".lower() == "true",
}))
PY
})"

if [ -n "${existing_id}" ]; then
  curl -fsS -X PUT "${api_base}/zones/${CF_ZONE_ID}/dns_records/${existing_id}" \
    -H "${auth_header}" \
    -H "${json_header}" \
    --data "${payload}"
  echo
  echo "Updated ${CANTOR_DNS_TYPE} record for ${CANTOR_DNS_NAME}."
else
  curl -fsS -X POST "${api_base}/zones/${CF_ZONE_ID}/dns_records" \
    -H "${auth_header}" \
    -H "${json_header}" \
    --data "${payload}"
  echo
  echo "Created ${CANTOR_DNS_TYPE} record for ${CANTOR_DNS_NAME}."
fi
