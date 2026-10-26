#!/usr/bin/env bash
# Simulate loss of one accounts-api replica, observe the Prometheus alert, then recover it.
# Runs only against the local Compose laboratory with synthetic data.
set -euo pipefail

ROOT="$(cd "$(dirname "\${BASH_SOURCE[0]}")/.." && pwd)"
BASE_URL="\${BASE_URL:-http://127.0.0.1:8080}"
ENV_FILE="\${ENV_FILE:-$ROOT/infra/.env}"
COMPOSE_ARGS=()
if [[ -f "$ENV_FILE" ]]; then COMPOSE_ARGS+=(--env-file "$ENV_FILE"); fi
COMPOSE_ARGS+=(-f "$ROOT/infra/docker-compose.yml")
compose() { docker compose "\${COMPOSE_ARGS[@]}" "$@"; }
fail() { echo "FAIL: $*" >&2; exit 1; }

replica_count() {
  curl --fail --silent --get \
    --data-urlencode 'query=count(up{job="accounts-api"})' \
    http://127.0.0.1:9090/api/v1/query |
    python3 -c 'import json,sys; r=json.load(sys.stdin).get("data",{}).get("result",[]); print(int(float(r[0]["value"][1])) if r else 0)'
}
alert_firing() {
  curl --fail --silent --get \
    --data-urlencode 'query=ALERTS{alertname="ServicoComReplicasDegradadas",alertstate="firing",job="accounts-api"}' \
    http://127.0.0.1:9090/api/v1/query |
    python3 -c 'import json,sys; print("yes" if json.load(sys.stdin).get("data",{}).get("result",[]) else "no")'
}

echo "== Incident 2: one accounts-api replica failure and recovery =="
initial="$(replica_count)"
[[ "$initial" -ge 2 ]] || fail "expected 2+ accounts-api targets before injection, found $initial"
container_id="$(compose ps --status running -q accounts-api | head -n 1)"
[[ -n "$container_id" ]] || fail "could not identify a running accounts-api replica"
started_epoch="$(date +%s)"
recovered=0
cleanup() {
  if [[ "$recovered" != 1 && -n "\${container_id:-}" ]]; then
    docker start "$container_id" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

echo "Stopping one replica: $container_id (Prometheus targets before injection: $initial)"
docker stop "$container_id" >/dev/null

deadline=$((SECONDS + 210))
while (( SECONDS < deadline )); do
  count="$(replica_count)" || count=0
  if [[ "$count" -eq $((initial - 1)) ]]; then break; fi
  sleep 3
done
[[ "\${count:-0}" -eq $((initial - 1)) ]] || fail "Prometheus did not observe the replica loss; last target count=\${count:-unknown}"

echo "One target disappeared from DNS-SD; waiting for ServicoComReplicasDegradadas to fire..."
while (( SECONDS < deadline )); do
  firing="$(alert_firing)" || firing=no
  if [[ "$firing" == "yes" ]]; then break; fi
  sleep 3
done
[[ "\${firing:-no}" == "yes" ]] || {
  compose logs --tail=100 prometheus accounts-api >&2 || true
  fail "degraded-replica alert did not fire within 210 seconds"
}
fired_epoch="$(date +%s)"
mttd=$((fired_epoch - started_epoch))
echo "OK: degradation alert fired; MTTD=\${mttd}s"

echo "Starting the stopped replica..."
docker start "$container_id" >/dev/null
deadline=$((SECONDS + 150))
while (( SECONDS < deadline )); do
  count="$(replica_count)" || count=0
  if [[ "$count" -ge "$initial" ]]; then
    if curl --silent --show-error --fail --connect-timeout 3 --max-time 10 "$BASE_URL/api/accounts/health" >/dev/null; then
      break
    fi
  fi
  sleep 3
done
[[ "\${count:-0}" -ge "$initial" ]] || fail "accounts-api did not restore $initial Prometheus targets"
curl --silent --show-error --fail --connect-timeout 3 --max-time 10 "$BASE_URL/api/accounts/health" >/dev/null || fail "API health route did not recover"
recovered_epoch="$(date +%s)"
mttr=$((recovered_epoch - started_epoch))
recovered=1

echo "Waiting for the degraded-replica alert to resolve..."
deadline=$((SECONDS + 90))
while (( SECONDS < deadline )); do
  firing="$(alert_firing)" || firing=yes
  if [[ "$firing" == "no" ]]; then
    echo "OK: replica recovered and alert resolved; MTTD=\${mttd}s MTTR=\${mttr}s"
    exit 0
  fi
  sleep 3
done
fail "replicas and API recovered but alert did not resolve within 90 seconds"
