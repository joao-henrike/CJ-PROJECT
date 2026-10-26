#!/usr/bin/env bash
set -euo pipefail

# Run from repository root. Starts short-lived curl probes attached to each
# actual Compose network to validate DNS and HTTP reachability.
COMPOSE_FILE="${COMPOSE_FILE:-infra/docker-compose.yml}"
ENV_FILE="${ENV_FILE:-infra/.env}"
BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"
compose_args=(-f "$COMPOSE_FILE")
if [[ -f "$ENV_FILE" ]]; then
  compose_args=(--env-file "$ENV_FILE" "${compose_args[@]}")
fi
compose() { docker compose "${compose_args[@]}" "$@"; }

network_for() {
  local service="$1" suffix="$2" container_id network
  container_id="$(compose ps -a -q "$service" | head -n 1)"
  if [[ -z "$container_id" ]]; then
    echo "FAIL: service $service has no running container" >&2
    exit 1
  fi
  network="$(docker inspect --format '{{range $name, $_ := .NetworkSettings.Networks}}{{println $name}}{{end}}' "$container_id" | grep -E "_$suffix$" | head -n 1 || true)"
  if [[ -z "$network" ]]; then
    echo "FAIL: cannot find network ending in _$suffix for $service" >&2
    exit 1
  fi
  printf '%s' "$network"
}

assert_network_addressing() {
  local label="$1" network="$2" expected_subnet="$3" expected_gateway="$4" actual internal
  actual="$(docker network inspect --format '{{(index .IPAM.Config 0).Subnet}} {{(index .IPAM.Config 0).Gateway}}' "$network")"
  if [[ "$actual" != "$expected_subnet $expected_gateway" ]]; then
    echo "FAIL: $label has '$actual'; expected '$expected_subnet $expected_gateway'" >&2
    exit 1
  fi
  echo "OK: $label subnet=$expected_subnet gateway=$expected_gateway"
}

probe_group() {
  local label="$1" network="$2"
  shift 2
  echo
  echo "== $label ($network) =="
  docker run --rm --network "$network" --pull=missing --entrypoint sh curlimages/curl:8.10.1 -ec '
    for url do
      printf "CHECK %s ... " "$url"
      curl --silent --show-error --fail --output /dev/null \
        --connect-timeout 3 --max-time 5 --retry 12 --retry-delay 1 \
        --retry-connrefused --retry-all-errors "$url"
      echo OK
    done
  ' sh "$@"
}

assert_status() {
  local path="$1" expected="$2" actual
  actual="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' "$BASE_URL$path" || true)"
  if [[ "$actual" != "$expected" ]]; then
    echo "FAIL: $path returned HTTP $actual; expected $expected" >&2
    exit 1
  fi
  echo "OK: $path -> HTTP $expected"
}

edge_net="$(network_for gateway edge_net)"
client_net="$(network_for load-generator client_net)"
bank_net="$(network_for gateway bank_net)"
data_net="$(network_for db data_net)"
observability_net="$(network_for prometheus observability_net)"

# Endereçamento IPAM é fixo; IPs de containers são dinâmicos e acessados por DNS.
assert_network_addressing "edge_net" "$edge_net" "172.30.10.0/24" "172.30.10.1"
assert_network_addressing "client_net" "$client_net" "172.30.20.0/24" "172.30.20.1"
assert_network_addressing "bank_net" "$bank_net" "172.30.30.0/24" "172.30.30.1"
assert_network_addressing "data_net" "$data_net" "172.30.50.0/24" "172.30.50.1"
assert_network_addressing "observability_net" "$observability_net" "172.30.40.0/24" "172.30.40.1"

assert_internal_network() {
  local name="$1" network="$2" actual
  actual="$(docker network inspect --format '{{.Internal}}' "$network")"
  if [[ "$actual" != "true" ]]; then
    echo "FAIL: $name must remain internal" >&2
    exit 1
  fi
  echo "OK: $name has internal=true"
}

container_has_network() {
  local service="$1" suffix="$2" container_id
  container_id="$(compose ps -a -q "$service" | head -n 1)"
  [[ -n "$container_id" ]] || return 1
  docker inspect --format '{{range $name, $_ := .NetworkSettings.Networks}}{{println $name}}{{end}}' "$container_id" |
    grep -Eq "_$suffix$"
}

assert_membership() {
  local service="$1" network="$2" expected="$3" actual
  if container_has_network "$service" "$network"; then
    actual=yes
  else
    actual=no
  fi
  if [[ "$actual" != "$expected" ]]; then
    echo "FAIL: $service membership in $network is $actual, expected $expected" >&2
    exit 1
  fi
  echo "OK: $service membership in $network = $actual"
}

assert_internal_network "client_net" "$client_net"
assert_internal_network "data_net" "$data_net"

# Garante replicas em execucao, nao apenas declaracoes YAML.
assert_min_replicas() {
  local service="$1" minimum="$2" actual
  actual="$(compose ps --status running -q "$service" | sed '/^$/d' | wc -l | tr -d '[:space:]')"
  if [[ "$actual" -lt "$minimum" ]]; then
    echo "FAIL: $service has $actual running replicas; expected at least $minimum" >&2
    exit 1
  fi
  echo "OK: $service has $actual running replicas (minimum $minimum)"
}
assert_min_replicas "gateway" 2
assert_min_replicas "firewall" 2
assert_min_replicas "edge-lb" 1
assert_min_replicas "frontend" 2
assert_min_replicas "auth-service" 2
assert_min_replicas "accounts-api" 2
assert_min_replicas "payments-service" 2

# PostgreSQL e as APIs SQL compartilham data_net; gateways e payments não.
assert_membership "edge-lb" "edge_net" yes
assert_membership "firewall" "edge_net" yes
assert_membership "firewall" "client_net" yes
assert_membership "db" "data_net" yes
assert_membership "postgres-exporter" "data_net" yes
assert_membership "postgres-exporter" "observability_net" yes
assert_membership "zabbix-agent2" "bank_net" yes
assert_membership "zabbix-agent2" "observability_net" yes
assert_membership "zabbix-db" "observability_net" yes
assert_membership "zabbix-db-init" "observability_net" yes
assert_membership "zabbix-db-init" "data_net" no
assert_membership "zabbix-db-init" "bank_net" no
assert_membership "zabbix-db" "data_net" no
assert_membership "zabbix-server" "data_net" no
assert_membership "auth-service" "data_net" yes
assert_membership "accounts-api" "data_net" yes
assert_membership "gateway" "data_net" no
assert_membership "payments-service" "data_net" no
assert_membership "db" "bank_net" no

# Verifica DNS + TCP do PostgreSQL usando a rede real, não apenas o YAML.
docker run --rm --network "$data_net" --pull=missing postgres:16-alpine \
  pg_isready -h db -p 5432 -U bank_app
echo "OK: PostgreSQL resolves and accepts connections on data_net"

# Confirm that PostgreSQL emits operational logs to stderr/stdout for Alloy.
for setting in log_connections log_disconnections log_lock_waits log_checkpoints; do
  value="$(compose exec -T db sh -c "psql -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -Atc 'SHOW $setting'")"
  if [[ "$value" != "on" ]]; then
    echo "FAIL: PostgreSQL setting $setting is '$value'; expected on" >&2
    exit 1
  fi
  echo "OK: PostgreSQL $setting=on"
done

# Gateway and firewall can see each other only on edge_net.
probe_group "Edge gateway resolution" "$edge_net" \
  http://gateway/gateway-health \
  http://gateway-standby/gateway-health \
  http://firewall/firewall-health

# The synthetic client reaches the firewall, not a direct gateway endpoint.
probe_group "Client ingress" "$client_net" http://firewall/firewall-health
if docker run --rm --network "$client_net" --pull=missing --entrypoint sh curlimages/curl:8.10.1 -ec \
  'if curl --silent --show-error --fail --connect-timeout 2 --max-time 3 http://gateway/gateway-health >/dev/null 2>&1; then
     echo "FAIL: gateway was directly reachable from client_net"; exit 1
   fi
   echo "OK: client_net cannot bypass the firewall"'; then
  :
else
  echo "FAIL: could not validate client_net isolation" >&2
  exit 1
fi

# Application services share bank_net; auth/accounts health also verifies SQL on data_net.
probe_group "Application network" "$bank_net" \
  http://frontend:3000/health \
  http://auth-service:3000/health \
  http://accounts-api:3000/health \
  http://payments-service:3000/health \
  http://gateway/gateway-health

# The monitoring services must resolve each other on observability_net.
# cAdvisor's /metrics payload can be several MB; the small root UI verifies HTTP readiness
# without downloading the entire payload. Prometheus target assertions below
# separately validate that cAdvisor metrics are actually scraped.
probe_group "Observability network" "$observability_net" \
  http://prometheus:9090/-/ready \
  http://alertmanager:9093/-/healthy \
  http://grafana:3000/api/health \
  http://node-exporter:9100/metrics \
  http://cadvisor:8080/ \
  http://postgres-exporter:9187/metrics

# Loki can take longer to initialise its ring on a fresh data volume. It is
# reachable as soon as it returns any HTTP response, but /ready stays 503
# until it can accept traffic; allow a separate, explicit readiness window.
wait_http() {
  local label="$1" network="$2" url="$3" attempts="$4"
  echo
  echo "== Waiting for $label =="
  docker run --rm --network "$network" --pull=missing --entrypoint sh curlimages/curl:8.10.1 -ec '
    url="$1"; max_attempts="$2"; label="$3"
    attempt=1
    status="000"
    while [ "$attempt" -le "$max_attempts" ]; do
      status="$(curl --location --silent --output /dev/null --write-out "%{http_code}" --max-time 3 "$url" 2>/dev/null || true)"
      if [ "$status" = "200" ]; then
        echo "CHECK $label ($url) ... OK"
        exit 0
      fi
      if [ $((attempt % 10)) -eq 0 ]; then
        echo "WAIT $label: HTTP $status ($attempt/$max_attempts)"
      fi
      sleep 1
      attempt=$((attempt + 1))
    done
    echo "FAIL: $label did not become ready; final HTTP status was $status"
    exit 1
  ' sh "$url" "$attempts" "$label"
}

wait_http "Loki readiness" "$observability_net" "http://loki:3100/ready" 60
wait_http "Alloy readiness" "$observability_net" "http://alloy:12345/-/ready" 30
wait_http "Zabbix web readiness" "$observability_net" "http://zabbix-web:8080/" 120

# Bootstrap creates the Zabbix host/items/triggers and rotates the default Admin password.
bootstrap_ok=0
for attempt in $(seq 1 120); do
  bootstrap_id="$(compose ps -a -q zabbix-bootstrap | head -n 1)"
  if [[ -n "$bootstrap_id" ]]; then
    state="$(docker inspect --format "{{.State.Status}} {{.State.ExitCode}}" "$bootstrap_id")"
    if [[ "$state" == "exited 0" ]]; then bootstrap_ok=1; break; fi
    if [[ "$state" == exited\ * ]] && [[ "$state" != "exited 0" ]]; then
      echo "FAIL: Zabbix bootstrap ended unexpectedly: $state" >&2
      docker logs "$bootstrap_id" || true
      exit 1
    fi
  fi
  sleep 5
done
if [[ "$bootstrap_ok" != "1" ]]; then
  echo "FAIL: Zabbix bootstrap did not complete within 10 minutes" >&2
  exit 1
fi
echo "OK: Zabbix host, active items and triggers provisioned"

# Exercise the Agent 2 LogQL path against Loki, not just the container health endpoint.
agent_id="$(compose ps -q zabbix-agent2 | head -n 1)"
if [[ -z "$agent_id" ]]; then
  echo "FAIL: Zabbix Agent 2 has no running container" >&2
  exit 1
fi
loki_state="$(docker exec "$agent_id" python3 /usr/local/bin/loki_monitor.py loki-health)" || {
  echo "FAIL: Zabbix Agent 2 cannot query Loki readiness" >&2
  exit 1
}
if [[ "$loki_state" != "1" ]]; then
  echo "FAIL: Zabbix Agent 2 reports Loki unavailable" >&2
  exit 1
fi
for category in critical database http_5xx auth_failures transaction_failures security_signals; do
  value="$(docker exec "$agent_id" python3 /usr/local/bin/loki_monitor.py log-count "$category")" || {
    echo "FAIL: Zabbix Agent 2 LogQL query failed for category $category" >&2
    exit 1
  }
  if [[ ! "$value" =~ ^[0-9]+$ ]]; then
    echo "FAIL: Zabbix Agent 2 returned non-numeric count for $category" >&2
    exit 1
  fi
  echo "OK: Zabbix LogQL count $category=$value"
done
postgres_state="$(docker exec "$agent_id" python3 /usr/local/bin/loki_monitor.py service-health postgres)" || {
  echo "FAIL: Zabbix Agent 2 PostgreSQL health check execution failed" >&2
  exit 1
}
if [[ "$postgres_state" != "1" ]]; then
  echo "FAIL: Zabbix Agent 2 reports PostgreSQL unavailable" >&2
  exit 1
fi
echo "OK: Zabbix Agent 2 confirms PostgreSQL pg_up=1"

# Require evidence that logs actually arrived in Loki, not only a healthy API.
logs_seen=0
for attempt in $(seq 1 30); do
  total_logs="$(docker exec "$agent_id" python3 /usr/local/bin/loki_monitor.py log-count all)" || {
    echo "FAIL: Loki ingestion count query failed" >&2
    exit 1
  }
  if [[ "$total_logs" =~ ^[0-9]+$ ]] && (( total_logs > 0 )); then
    logs_seen=1
    break
  fi
  sleep 2
done
if [[ "$logs_seen" != "1" ]]; then
  echo "FAIL: no container log entries were found in Loki in the last five minutes" >&2
  exit 1
fi
echo "OK: Loki has received container logs in the last five minutes ($total_logs entries)"

# Public paths must route through firewall -> gateway -> correct API.
assert_status "/api/auth/health" "200"
assert_status "/api/accounts/health" "200"
assert_status "/api/payments/health" "200"
assert_status "/api/accounts/balance/me" "401"
assert_status "/api/pix/keys" "401"
assert_status "/api/pix/metrics" "404"
assert_status "/api/unknown/route" "404"

transfer_status="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' -X POST "$BASE_URL/api/accounts/transfers" || true)"
if [[ "$transfer_status" != "401" ]]; then
  echo "FAIL: /api/accounts/transfers returned HTTP $transfer_status without a JWT; expected 401" >&2
  exit 1
fi
echo "OK: POST /api/accounts/transfers -> HTTP 401 (route reached, JWT required)"

# Verify Prometheus can scrape both bank_net and observability_net targets.
# Give the first scrape cycles time to complete after the Compose startup.
target_check_ok=0
for attempt in $(seq 1 20); do
  target_json="$(curl --silent --show-error --fail http://127.0.0.1:9090/api/v1/targets 2>/dev/null || true)"
  if [[ -n "$target_json" ]] && printf '%s' "$target_json" | python3 -c '
import json
import sys

payload = json.load(sys.stdin)
targets = payload.get("data", {}).get("activeTargets", [])
required = {"prometheus", "node-exporter", "cadvisor", "postgres", "frontend", "auth-service", "accounts-api", "payments-service"}
replicated = {"frontend", "auth-service", "accounts-api", "payments-service"}
present = {target.get("labels", {}).get("job") for target in targets}
counts = {job: sum(1 for target in targets if target.get("labels", {}).get("job") == job) for job in replicated}
down = [
    target for target in targets
    if target.get("labels", {}).get("job") in required and target.get("health") != "up"
]
sys.exit(0 if not (required - present) and not down and all(counts[job] >= 2 for job in replicated) else 1)
' >/dev/null 2>&1; then
    target_check_ok=1
    break
  fi
  sleep 2
done
if [[ "$target_check_ok" != "1" ]]; then
  echo "FAIL: Prometheus targets did not all become UP within 40 seconds" >&2
  curl --silent http://127.0.0.1:9090/api/v1/targets || true
  exit 1
fi
echo "OK: Prometheus scrapes infrastructure and all app replicas (DNS-SD targets UP)"

# A reachable exporter is insufficient: verify the real PostgreSQL connection.
pg_up_value="$(curl --silent --show-error --fail --get --data-urlencode 'query=pg_up' http://127.0.0.1:9090/api/v1/query | python3 -c 'import json, sys; d=json.load(sys.stdin).get("data",{}).get("result",[]); print("1" if d and all(float(item["value"][1]) == 1 for item in d) else "0")')"
if [[ "$pg_up_value" != "1" ]]; then
  echo "FAIL: postgres-exporter is reachable but PostgreSQL pg_up is not 1" >&2
  exit 1
fi
echo "OK: postgres-exporter confirms PostgreSQL pg_up=1"


# Inspect Docker's actual port bindings. "compose port" may print an
# error message for an unpublished port, creating a false positive if its
# output is treated as a binding.
gateway_id="$(compose ps -q gateway | head -n 1)"
if [[ -z "$gateway_id" ]]; then
  echo "FAIL: gateway has no running container" >&2
  exit 1
fi
published_ports="$(docker inspect --format '{{range $port, $bindings := .NetworkSettings.Ports}}{{if $bindings}}{{$port}}={{range $bindings}}{{.HostIp}}:{{.HostPort}} {{end}}{{end}}{{end}}' "$gateway_id")"
if [[ -n "$published_ports" ]]; then
  echo "FAIL: gateway has host-published ports: $published_ports" >&2
  exit 1
fi
echo "OK: gateway has no direct host-published port"

# Firewall replicas must not publish host ports; only edge-lb owns local entry ports.
firewall_id="$(compose ps -q firewall | head -n 1)"
fw_ports="$(docker inspect --format '{{range $port, $bindings := .NetworkSettings.Ports}}{{if $bindings}}{{$port}}={{range $bindings}}{{.HostIp}}:{{.HostPort}} {{end}}{{end}}{{end}}' "$firewall_id")"
if [[ -n "$fw_ports" ]]; then echo "FAIL: firewall replica publishes host ports: $fw_ports" >&2; exit 1; fi
echo "OK: firewall replicas have no host port conflict"

echo
echo "OK: internal network and Proxy/API Gateway routes passed."
