#!/usr/bin/env bash
# Integration test for the real Docker Compose autoscaler.
# Start the full stack with infra/docker-compose.autoscaling-test.yml first.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_ARGS=(-f "$ROOT/infra/docker-compose.yml" -f "$ROOT/infra/docker-compose.autoscaling-test.yml" --profile autoscaling)
compose() { docker compose "${COMPOSE_ARGS[@]}" "$@"; }

fail() { echo "FAIL: $*" >&2; exit 1; }
count_replicas() { compose ps --status running -q auth-service | sed '/^$/d' | wc -l | tr -d '[:space:]'; }

wait_for_replicas() {
  local expected="$1" timeout_seconds="$2" deadline count
  deadline=$((SECONDS + timeout_seconds))
  while (( SECONDS < deadline )); do
    count="$(count_replicas)"
    if [[ "$count" == "$expected" ]]; then
      echo "OK: auth-service has $count running replicas"
      return 0
    fi
    sleep 2
  done
  compose logs --tail=100 autoscaler || true
  fail "auth-service did not reach $expected replicas (current: $(count_replicas))"
}

echo "== Autoscaler integration test =="
compose stop load-generator >/dev/null 2>&1 || true
wait_for_replicas 2 60

container_id="$(compose ps -q auth-service | head -n 1)"
[[ -n "$container_id" ]] || fail "auth-service has no running container"
network="$(docker inspect --format '{{range $name, $_ := .NetworkSettings.Networks}}{{println $name}}{{end}}' "$container_id" | grep -E '_bank_net$' | head -n 1 || true)"
[[ -n "$network" ]] || fail "could not find the Compose bank_net"

echo "Generating a bounded burst of internal health requests (without the edge rate limiter)..."
docker run --rm --network "$network" --pull=missing --entrypoint sh curlimages/curl:8.10.1 -ec '
  i=0
  while [ "$i" -lt 120 ]; do
    curl --silent --show-error --fail --connect-timeout 2 --max-time 5 http://auth-service:3000/health >/dev/null &
    i=$((i + 1))
    if [ "$((i % 20))" -eq 0 ]; then wait; fi
  done
  wait
'

wait_for_replicas 3 90

echo "Waiting for the RPS window to become idle and scale-in hysteresis to fire..."
wait_for_replicas 2 100

echo "OK: autoscaler scaled out to 3 replicas and back to 2"
