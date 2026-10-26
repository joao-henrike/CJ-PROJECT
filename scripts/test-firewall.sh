#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"

status() {
  curl --silent --output /dev/null --write-out '%{http_code}' "$1"
}

[ "$(status "$BASE_URL/firewall-health")" = "200" ] || { echo "FAIL: firewall health"; exit 1; }
[ "$(status "$BASE_URL/")" = "200" ] || { echo "FAIL: frontend route"; exit 1; }
[ "$(status "$BASE_URL/metrics")" = "404" ] || { echo "FAIL: /metrics must be private"; exit 1; }
[ "$(status "$BASE_URL/api/auth/metrics")" = "404" ] || { echo "FAIL: auth metrics must be private"; exit 1; }
[ "$(status "$BASE_URL/.env")" = "404" ] || { echo "FAIL: .env URL must be blocked"; exit 1; }

method_status="$(curl --silent --output /dev/null --write-out '%{http_code}' -X TRACE "$BASE_URL/")"
[ "$method_status" = "405" ] || { echo "FAIL: TRACE returned $method_status, expected 405"; exit 1; }

echo "OK: firewall baseline rules passed."
