#!/usr/bin/env bash
set -euo pipefail
BASE="${BASE_URL:-http://127.0.0.1:8080}"
STANDBY="${STANDBY_URL:-http://127.0.0.1:8090}"
COMPOSE_FILE="${COMPOSE_FILE:-infra/docker-compose.yml}"
COMPOSE_ENV_FILE="${COMPOSE_ENV_FILE:-infra/.env}"

compose() {
  docker compose --env-file "$COMPOSE_ENV_FILE" -f "$COMPOSE_FILE" "$@"
}

wait_http() {
  local url="$1" tries="${2:-40}" i
  for ((i=1;i<=tries;i++)); do
    curl -fsS --max-time 3 "$url" >/dev/null 2>&1 && return 0
    sleep 2
  done
  echo "ERRO: timeout esperando $url" >&2
  return 1
}

wait_http "$BASE/gateway-health"
wait_http "$STANDBY/gateway-health"

for endpoint in   "$BASE/api/auth/health"   "$BASE/api/accounts/health"   "$BASE/api/payments/health"; do
  wait_http "$endpoint"
done

wait_http "http://127.0.0.1:9090/-/ready"
wait_http "http://127.0.0.1:9093/-/ready"
wait_http "http://127.0.0.1:3001/api/health"
wait_http "http://127.0.0.1:3100/ready"

compose exec -T db pg_isready -U bank_admin -d banco_aurora

for service in gateway gateway-standby frontend auth-service accounts-api payments-service autoscaler load-generator db prometheus alertmanager node-exporter cadvisor grafana loki promtail; do
  compose ps --status running --services | grep -qx "$service" || {
    echo "ERRO: serviço não está running: $service" >&2
    compose ps >&2 || true
    exit 1
  }
done

victim="$(compose ps -q accounts-api | head -n1)"
test -n "$victim"
docker stop "$victim" >/dev/null
sleep 3
wait_http "$BASE/api/accounts/health"
compose up -d accounts-api >/dev/null
sleep 5
wait_http "$BASE/api/accounts/health"

bash scripts/smoke-test.sh "$BASE"
echo "E2E DEPLOYMENT OK"
