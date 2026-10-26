#!/usr/bin/env bash
# Controlled local/CI validation of the failed-login Prometheus alert.
# Generates only synthetic failed logins against the lab's seeded account.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/infra/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/infra/docker-compose.yml}"
COMPOSE_ARGS=()
if [[ -f "$ENV_FILE" ]]; then COMPOSE_ARGS+=(--env-file "$ENV_FILE"); fi
COMPOSE_ARGS+=(-f "$COMPOSE_FILE")
compose() { docker compose "${COMPOSE_ARGS[@]}" "$@"; }
fail() { echo "FAIL: $*" >&2; exit 1; }

echo "== Security incident test: failed login burst =="
compose stop load-generator >/dev/null 2>&1 || true
container_id="$(compose ps -q auth-service | head -n 1)"
[[ -n "$container_id" ]] || fail "auth-service is not running"
network="$(docker inspect --format '{{range $name, $_ := .NetworkSettings.Networks}}{{println $name}}{{end}}' "$container_id" | grep -E '_bank_net$' | head -n 1 || true)"
[[ -n "$network" ]] || fail "could not find bank_net"

started="$(date +%s)"
echo "Sending 220 intentionally invalid logins directly to auth-service on the internal Docker network..."
docker run --rm --network "$network" --pull=missing --entrypoint sh curlimages/curl:8.10.1 -ec '
  batch=0
  while [ "$batch" -lt 11 ]; do
    pids=""
    count=0
    while [ "$count" -lt 20 ] && [ "$batch" -lt 11 ]; do
      ( code="$(curl --silent --show-error --output /dev/null --write-out "%{http_code}" --connect-timeout 2 --max-time 15 -X POST http://auth-service:3000/login -H "Content-Type: application/json" -d "{"username":"cliente1","password":"invalid-lab-password"}")"
        if [ "$code" != "401" ]; then echo "Unexpected login status: $code" >&2; exit 1; fi
      ) &
      pids="$pids $!"
      count=$((count + 1))
      batch=$((batch + 1))
    done
    for pid in $pids; do wait "$pid"; done
  done
'

echo "Waiting for Prometheus alert PicoDeAutenticacoesMalsucedidas to enter firing..."
deadline=$((SECONDS + 210))
while (( SECONDS < deadline )); do
  state="$(curl --fail --silent http://127.0.0.1:9090/api/v1/alerts |
    python3 -c 'import json,sys; data=json.load(sys.stdin).get("data",{}).get("alerts",[]); print(next((x.get("state","") for x in data if x.get("labels",{}).get("alertname")=="PicoDeAutenticacoesMalsucedidas"),"absent"))' 2>/dev/null || true)"
  if [[ "$state" == "firing" ]]; then
    elapsed=$(( $(date +%s) - started ))
    echo "OK: failed-login alert fired; observed detection time from test start=${elapsed}s"
    exit 0
  fi
  sleep 3
done

curl --fail --silent --get --data-urlencode 'query=sum(rate(bank_login_attempts_total{result="failure"}[5m]))' http://127.0.0.1:9090/api/v1/query || true
compose logs --tail=80 auth-service prometheus
fail "the failed-login alert did not enter firing within 210 seconds"
