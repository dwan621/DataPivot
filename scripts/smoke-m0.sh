#!/usr/bin/env bash
set -euo pipefail

API_BASE=${API_BASE:-http://localhost:8000}
WEB_BASE=${WEB_BASE:-http://localhost:5173}

echo "== healthz =="
curl -fsS "$API_BASE/healthz" | jq -e '.status == "ok" and .service == "datapivot-api"' >/dev/null
echo "OK healthz"

echo "== readyz =="
READY_STATUS=$(curl -sS -o /tmp/datapivot-readyz.json -w '%{http_code}' "$API_BASE/readyz")
if [ "$READY_STATUS" = "200" ]; then
  jq -e '.status == "ok"' /tmp/datapivot-readyz.json >/dev/null
  echo "OK readyz"
else
  echo "WARN readyz=$READY_STATUS (optional dependency unavailable, e.g. Doris not started in lite profile)"
  cat /tmp/datapivot-readyz.json
  echo
fi

echo "== five-role login =="
for user in admin ops engineer analyst viewer; do
  tokens=$(curl -fsS -X POST "$API_BASE/api/v1/auth/login" \
    -H 'Content-Type: application/json' \
    -d "{\"username\":\"$user\",\"password\":\"DataPivot@2026\"}")
  access=$(jq -r '.access_token // empty' <<<"$tokens")
  refresh=$(jq -r '.refresh_token // empty' <<<"$tokens")
  test -n "$access"
  test -n "$refresh"
  me=$(curl -fsS "$API_BASE/api/v1/auth/me" -H "Authorization: Bearer $access")
  jq -e --arg u "$user" '.username == $u' <<<"$me" >/dev/null
  echo "OK $user"
done

echo "== frontend =="
WEB_STATUS=$(curl -fsS -o /dev/null -w '%{http_code}' "$WEB_BASE/")
test "$WEB_STATUS" = "200"
echo "OK frontend ($WEB_STATUS)"

echo "M0 SMOKE OK"
