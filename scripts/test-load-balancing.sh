#!/usr/bin/env bash
# Verify that real requests reach more than one frontend replica through the local ingress.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/infra/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/infra/docker-compose.yml}"
BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"
COMPOSE_ARGS=()
if [[ -f "$ENV_FILE" ]]; then COMPOSE_ARGS+=(--env-file "$ENV_FILE"); fi
COMPOSE_ARGS+=(-f "$COMPOSE_FILE")
compose() { docker compose "${COMPOSE_ARGS[@]}" "$@"; }
fail() { echo "FAIL: $*" >&2; exit 1; }

count="$(compose ps --status running -q frontend | sed '/^$/d' | wc -l | tr -d '[:space:]')"
[[ "$count" -ge 2 ]] || fail "expected at least 2 running frontend replicas, found $count"
count="$(compose ps --status running -q gateway | sed '/^$/d' | wc -l | tr -d '[:space:]')"
[[ "$count" -ge 2 ]] || fail "expected at least 2 running gateway replicas, found $count"

since="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "Sending 80 successful HTTP requests through $BASE_URL ..."
for batch in 1 2 3 4; do
  pids=""
  for n in $(seq 1 20); do
    (
      code="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' --connect-timeout 3 --max-time 10 "$BASE_URL/")"
      [[ "$code" == "200" ]] || { echo "Unexpected HTTP status: $code" >&2; exit 1; }
    ) &
    pids="$pids $!"
  done
  for pid in $pids; do wait "$pid"; done
done
sleep 2

upstreams="$(compose logs --no-color --since "$since" gateway 2>/dev/null |
  grep '"uri":"/"' |
  sed -n 's/.*"upstream":"\([^"]*\)".*/\1/p' |
  tr ',' '\n' | sed 's/^[[:space:]]*//;s/:3000$//' | sort -u)"
unique="$(printf '%s\n' "$upstreams" | sed '/^$/d' | wc -l | tr -d '[:space:]')"
if [[ "$unique" -lt 2 ]]; then
  echo "Observed upstreams: $upstreams" >&2
  compose logs --no-color --since "$since" gateway >&2 || true
  fail "requests did not demonstrate distribution across at least 2 frontend replicas"
fi
echo "OK: requests reached $unique distinct frontend upstreams"
