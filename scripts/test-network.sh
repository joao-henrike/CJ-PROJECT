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
  container_id="$(compose ps -q "$service" | head -n 1)"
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

# Detect strict IPAM when configured; allow Docker-assigned CIDRs when the
# user's local Compose deliberately omits subnets to avoid overlapping clones.
network_cidrs=()
assert_network_addressing() {
  local label="$1" network="$2" expected_subnet="$3" expected_gateway="$4"
  local actual configured subnet gateway
  actual="$(docker network inspect --format '{{(index .IPAM.Config 0).Subnet}} {{(index .IPAM.Config 0).Gateway}}' "$network")"
  read -r subnet gateway <<< "$actual"
  if [[ -z "$subnet" || -z "$gateway" || "$subnet" == "<no" ]]; then
    echo "FAIL: $label has no valid Docker IPAM subnet/gateway: $actual" >&2
    exit 1
  fi
  configured="$(compose config --format json | python3 -c '
import json, sys
entry = json.load(sys.stdin)["networks"][sys.argv[1]]
configs = (entry.get("ipam") or {}).get("config") or []
if configs and configs[0].get("subnet") and configs[0].get("gateway"):
    print(configs[0]["subnet"] + " " + configs[0]["gateway"])
' "$label")"
  if [[ -n "$configured" && "$actual" != "$configured" ]]; then
    echo "FAIL: $label has '$actual'; Compose explicitly requires '$configured'" >&2
    exit 1
  fi
  network_cidrs+=("$label:$subnet")
  echo "OK: $label subnet=$subnet gateway=$gateway (Compose IPAM policy respected)"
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
zabbix_net="$(network_for zabbix-server zabbix_net)"

# Preserve strict configured IPAM, but support Docker-assigned nonoverlapping subnets.
assert_network_addressing "edge_net" "$edge_net" "172.30.10.0/24" "172.30.10.1"
assert_network_addressing "client_net" "$client_net" "172.30.20.0/24" "172.30.20.1"
assert_network_addressing "bank_net" "$bank_net" "172.30.30.0/24" "172.30.30.1"
assert_network_addressing "data_net" "$data_net" "172.30.50.0/24" "172.30.50.1"
assert_network_addressing "observability_net" "$observability_net" "172.30.40.0/24" "172.30.40.1"
assert_network_addressing "zabbix_net" "$zabbix_net" "172.30.60.0/24" "172.30.60.1"

# CIDRs may change between local Compose deployments, but must never overlap.
python3 - "${network_cidrs[@]}" <<'PY'
import ipaddress
import sys
nets = []
for item in sys.argv[1:]:
    label, raw = item.split(":", 1)
    net = ipaddress.ip_network(raw, strict=False)
    for previous_label, previous in nets:
        if net.overlaps(previous):
            raise SystemExit(f"FAIL: Docker network overlap: {label}={net} and {previous_label}={previous}")
    nets.append((label, net))
print("OK: all six actual Docker subnets are distinct and nonoverlapping")
PY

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
  container_id="$(compose ps -q "$service" | head -n 1)"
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
assert_internal_network "zabbix_net" "$zabbix_net"

# MariaDB e as APIs SQL compartilham data_net; gateways e payments não.
assert_membership "db" "data_net" yes
assert_membership "auth-service" "data_net" yes
assert_membership "accounts-api" "data_net" yes
assert_membership "gateway" "data_net" no
assert_membership "payments-service" "data_net" no
assert_membership "db" "bank_net" no

# Zabbix tem banco e plano de controle isolados; apenas o agente toca data_net.
assert_membership "zabbix-db" "zabbix_net" yes
assert_membership "zabbix-server" "zabbix_net" yes
assert_membership "zabbix-server" "data_net" no
assert_membership "zabbix-db" "data_net" no
assert_membership "zabbix-web" "observability_net" yes
assert_membership "zabbix-agent2" "zabbix_net" yes
assert_membership "zabbix-agent2" "data_net" yes

# Verifica conexão autenticada com MariaDB usando a rede real.
# Lê as variáveis do container para também funcionar na CI sem infra/.env.
db_password="$(compose exec -T db sh -ec 'printf %s "$DB_APP_PASSWORD"')"
db_name="$(compose exec -T db sh -ec 'printf %s "$MARIADB_DATABASE"')"
: "${db_password:?DB_APP_PASSWORD ausente no container MariaDB}"
: "${db_name:?MARIADB_DATABASE ausente no container MariaDB}"
docker run --rm --network "$data_net" --pull=missing -e "MYSQL_PWD=$db_password" mariadb:11.4 \
  mariadb --protocol=tcp -h db -P 3306 -u bank_app -D "$db_name" -N -e "SELECT 1" | grep -qx "1"
echo "OK: MariaDB resolves and accepts authenticated queries on data_net"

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
probe_group "Observability network" "$observability_net" \
  http://prometheus:9090/-/ready \
  http://alertmanager:9093/-/healthy \
  http://grafana:3000/api/health \
  http://node-exporter:9100/metrics \
  http://cadvisor:8080/metrics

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
      status="$(curl --silent --output /dev/null --write-out "%{http_code}" --max-time 3 "$url" 2>/dev/null || true)"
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

# End-to-end test of Alloy => Loki using the long-running firewall.
# Nginx logs the sanitized URL path, so generate a unique non-sensitive path
# and verify that it reaches Docker logs before checking Loki ingestion.
firewall_container_id="$(compose ps -q firewall)"
if [[ -z "$firewall_container_id" ]]; then
  echo "FAIL: no firewall container for Alloy logging test" >&2
  exit 1
fi
probe_marker="cj_alloy_ingestion_$(date -u +%s)-$RANDOM"
curl --silent --show-error --output /dev/null \
  "http://127.0.0.1:8080/__ci-alloy/$probe_marker"
firewall_log_output="$(docker logs --tail 75 "$firewall_container_id" 2>&1)"
if [[ "$firewall_log_output" != *"$probe_marker"* ]]; then
  echo "FAIL: Nginx did not emit its request marker into Docker logs" >&2
  printf '%s\n' "$firewall_log_output" | tail -n 15 >&2
  exit 1
fi
loki_ingestion_ok=0
query_response=""
for attempt in $(seq 1 45); do
  # Emit the same safe request throughout the readiness window so collection
  # is proven even when Alloy's tailers discover the firewall asynchronously.
  curl --silent --show-error --output /dev/null \
    "http://127.0.0.1:8080/__ci-alloy/$probe_marker" || true
  query="{job=\"containers\",container=\"firewall\"} |= \"$probe_marker\""
  query_response="$(curl --silent --show-error --fail --get \
    --data-urlencode "query=$query" \
    --data-urlencode "start=$(date -u -d '5 minutes ago' +%s%N)" \
    --data-urlencode "end=$(date -u +%s%N)" \
    --data-urlencode "limit=10" \
    "http://127.0.0.1:3100/loki/api/v1/query_range" 2>/dev/null || true)"
  if [[ -n "$query_response" ]] && printf '%s' "$query_response" | python3 -c '
import json
import sys

marker = sys.argv[1]
try:
    payload = json.load(sys.stdin)
except (json.JSONDecodeError, ValueError):
    raise SystemExit(1)

for stream in payload.get("data", {}).get("result", []):
    for _, line in stream.get("values", []):
        if marker in line:
            raise SystemExit(0)
raise SystemExit(1)
' "$probe_marker"; then
    loki_ingestion_ok=1
    break
  fi
  sleep 2
done

if [[ "$loki_ingestion_ok" != "1" ]]; then
  echo "FAIL: Alloy did not deliver the firewall request marker to Loki within 90 seconds" >&2
  echo "Loki last query response (first 1500 chars):" >&2
  printf '%s' "$query_response" | head -c 1500 >&2 || true
  echo >&2
  echo "Latest firewall stream entries in Loki (timestamps and marker presence):" >&2
  curl --silent --show-error --fail --get \
    --data-urlencode 'query={job="containers",container="firewall"}' \
    --data-urlencode "start=$(date -u -d '10 minutes ago' +%s%N)" \
    --data-urlencode "end=$(date -u +%s%N)" \
    --data-urlencode "limit=30" \
    --data-urlencode "direction=backward" \
    "http://127.0.0.1:3100/loki/api/v1/query_range" | python3 -c '
import json,sys,datetime
needle=sys.argv[1]
try:
    data=json.load(sys.stdin)
    rows=[(int(ts),line) for group in data.get("data",{}).get("result",[]) for ts,line in group.get("values",[])]
    for ts,line in sorted(rows,reverse=True)[:15]:
        stamp=datetime.datetime.fromtimestamp(ts/1e9,datetime.timezone.utc).isoformat()
        print(stamp,"marker=",needle in line,"size=",len(line))
    print("count_recent=",len(rows))
except Exception as err:
    print("Loki firewall diagnostic unavailable:",err)
' "$probe_marker" >&2 || true
  echo "Docker firewall log recent timestamps (newest 8):" >&2
  docker logs --timestamps --tail 8 "$firewall_container_id" 2>&1 |
    sed -E 's/(.{45}).*/\\1 [line redacted]/' >&2 || true
  echo "Alloy Docker source recent logs:" >&2
  compose logs --no-color --tail=75 alloy >&2 || true
  echo "Alloy file-reader and relabel metrics:" >&2
  docker run --rm --network "$observability_net" --pull=missing --entrypoint sh curlimages/curl:8.10.1 -ec '
    curl --silent http://alloy:12345/metrics | grep -E "loki_source_file_|loki_relabel_|loki_process_dropped_lines" | head -n 35 || true
  ' >&2 || true
  echo "Loki known streams (job=containers, labels only):" >&2
  curl --silent --show-error --get \
    --data-urlencode 'match[]={job="containers"}' \
    --data-urlencode "start=$(date -u -d '10 minutes ago' +%s%N)" \
    --data-urlencode "end=$(date -u +%s%N)" \
    "http://127.0.0.1:3100/loki/api/v1/series" | python3 -c '
import json,sys
try:
    d=json.load(sys.stdin)
    for item in d.get("data",[])[:25]:
        print({k: str(v)[:75] for k,v in item.items()})
except Exception as exc:
    print("Diagnostic unavailable:",exc)
' >&2 || true
  exit 1
fi
echo "OK: Alloy delivered repeated firewall request logs to Loki"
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
required = {"prometheus", "node-exporter", "cadvisor", "frontend", "auth-service", "accounts-api", "payments-service"}
present = {target.get("labels", {}).get("job") for target in targets}
down = [
    target for target in targets
    if target.get("labels", {}).get("job") in required and target.get("health") != "up"
]
sys.exit(0 if not (required - present) and not down else 1)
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
echo "OK: Prometheus scrapes all expected services (targets UP)"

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

echo
echo "OK: internal network and Proxy/API Gateway routes passed."
