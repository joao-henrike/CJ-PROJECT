#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"

status() {
  curl --silent --output /dev/null --write-out '%{http_code}' "$1"
}

[ "$(status "$BASE_URL/firewall-health")" = "200" ] || { echo "FAIL: firewall health"; exit 1; }

put_status="$(curl --silent --output /dev/null --write-out '%{http_code}' --max-time 10 \
  -X PUT -H 'Content-Type: application/json' --data '{}' \
  "$BASE_URL/api/accounts/security/settings")"
[ "$put_status" = "401" ] || {
  echo "FAIL: PUT security settings returned $put_status; expected 401 from authentication, not a firewall 405"
  exit 1
}
delete_status="$(curl --silent --output /dev/null --write-out '%{http_code}' --max-time 10 \
  -X DELETE "$BASE_URL/api/accounts/security/sessions/test-session")"
[ "$delete_status" = "401" ] || {
  echo "FAIL: DELETE session revocation returned $delete_status; expected 401 from authentication"
  exit 1
}
[ "$(status "$BASE_URL/")" = "200" ] || { echo "FAIL: frontend route"; exit 1; }
[ "$(status "$BASE_URL/metrics")" = "404" ] || { echo "FAIL: /metrics must be private"; exit 1; }
[ "$(status "$BASE_URL/api/auth/metrics")" = "404" ] || { echo "FAIL: auth metrics must be private"; exit 1; }
[ "$(status "$BASE_URL/.env")" = "404" ] || { echo "FAIL: .env URL must be blocked"; exit 1; }

method_status="$(curl --silent --output /dev/null --write-out '%{http_code}' -X TRACE "$BASE_URL/")"
[ "$method_status" = "405" ] || { echo "FAIL: TRACE returned $method_status, expected 405"; exit 1; }

cors_headers="$(curl --silent --show-error --dump-header - --output /dev/null -X OPTIONS \
  -H 'Origin: http://127.0.0.1:8081' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type,idempotency-key,x-transaction-totp' \
  "$BASE_URL/api/auth/login")"
printf '%s\n' "$cors_headers" | grep -qi '^HTTP/.* 204' ||
  { echo "FAIL: CORS preflight should return 204"; exit 1; }
printf '%s\n' "$cors_headers" | grep -qi '^Access-Control-Allow-Origin: http://127.0.0.1:8081' ||
  { echo "FAIL: local Expo origin not allowed"; exit 1; }

printf '%s\n' "$cors_headers" | grep -qi '^Access-Control-Allow-Headers:.*X-Transaction-TOTP' ||
  { echo "FAIL: CORS does not allow transaction TOTP header"; exit 1; }

blocked_headers="$(curl --silent --show-error --dump-header - --output /dev/null -X OPTIONS \
  -H 'Origin: https://untrusted.example' \
  -H 'Access-Control-Request-Method: POST' \
  "$BASE_URL/api/auth/login")"
if printf '%s\n' "$blocked_headers" | grep -qi '^Access-Control-Allow-Origin:'; then
  echo "FAIL: arbitrary origin unexpectedly received CORS permission"
  exit 1
fi

echo "OK: firewall baseline rules and local-only CORS passed."
