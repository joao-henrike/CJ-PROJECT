# Called only for temporary, verified archives. Never attaches production volumes.
restore_boot_cleanup(){
  if [[ -n "${restore_boot_id:-}" ]]; then
    [[ "$restore_boot_id" =~ ^[0-9a-f]{64}$ ]] || return 1
    [[ $(docker inspect "$restore_boot_id" --format '{{index .Config.Labels "cjbank.restore-test"}}' 2>/dev/null) == "$restore_test_token" ]] || return 1
    docker rm -f "$restore_boot_id" >/dev/null || return 1
    restore_boot_id=''
  fi
  if [[ -n "${restore_boot_network:-}" ]]; then
    [[ $(docker network inspect "$restore_boot_network" --format '{{index .Labels "cjbank.restore-test"}}' 2>/dev/null) == "$restore_test_token" ]] || return 1
    docker network rm "$restore_boot_network" >/dev/null || return 1
    restore_boot_network=''
  fi
}
restore_boot_diagnose(){
  local id="$1"
  docker inspect "$id" --format 'RESTORE BOOT: status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
  docker logs --tail 100 "$id" 2>&1 | py -c '
import sys
raw=sys.stdin.read().lower()
patterns={"no_private_ip":("no private ip","no usable address","failed to get final advertise address"),"permission":("permission denied","read-only file system"),"config":("error parsing config","yaml:","failed to validate config"),"storage":("no space left","failed to open","corrupt"),"ring":("error initialising module","error initializing module","ring has no","empty ring"),"bind":("address already in use","cannot assign requested address")}
print("RESTORE BOOT log categories:",", ".join(k for k,v in patterns.items() if any(x in raw for x in v)) or "unclassified")' || true
}
restore_service_boot(){
  local key="$1" archive="$2" service target port probe img id user stamp boot_network=none
  local -a flags=() args=()
  case "$key" in
    grafana_data)
      service=grafana; target=/var/lib/grafana; port=3000; probe=/api/health
      flags=(--user 472 -e GF_ANALYTICS_REPORTING_ENABLED=false -e GF_ANALYTICS_CHECK_FOR_UPDATES=false -e GF_ANALYTICS_CHECK_FOR_PLUGIN_UPDATES=false -e GF_PLUGINS_PREINSTALL_DISABLED=true -e GF_PLUGINS_PREINSTALL_AUTO_UPDATE=false)
      ;;
    prometheus_data)
      service=prometheus; target=/prometheus; port=9090; probe=/-/ready
      flags=(--mount "type=bind,source=$ROOT/scripts/consolidation/restore-prometheus.yml,target=/etc/prometheus/restore.yml,readonly")
      args=(--config.file=/etc/prometheus/restore.yml --storage.tsdb.path=/prometheus --storage.tsdb.retention.time=30d)
      ;;
    loki_data)
      service=loki; target=/loki; port=3100; probe=/ready
      flags=(--mount "type=bind,source=$ROOT/logging/loki/loki-config.yml,target=/etc/loki/restore.yml,readonly")
      args=(-config.file=/etc/loki/restore.yml)
      ;;
    alertmanager_data)
      service=alertmanager; target=/alertmanager; port=9093; probe=/-/ready
      flags=(--mount "type=bind,source=$ROOT/scripts/consolidation/restore-alertmanager.yml,target=/etc/alertmanager/restore.yml,readonly")
      args=(--config.file=/etc/alertmanager/restore.yml --storage.path=/alertmanager --cluster.listen-address=)
      ;;
    *) return 0 ;;
  esac
  [[ $(docker volume inspect "$restore_test_volume" --format '{{index .Labels "cjbank.restore-test"}}') == "$restore_test_token" ]] || die 'volume temporario invalido'
  id=$(main_dc ps -q "$service")
  [[ "$id" =~ ^[0-9a-f]{12,64}$ ]] || die "servico unico esperado: $service"
  img=$(docker inspect "$id" --format '{{.Image}}')
  cached "$img"
  if [[ "$service" == loki ]]; then
    # Loki's ring requires a usable private interface in single-binary mode.
    # The bridge is dedicated to this test, internal and never joined to live services.
    local candidate="cjbank-restore-net-$restore_test_token"
    if docker network inspect "$candidate" >/dev/null 2>&1; then die 'colisao de rede de restore'; fi
    docker network create --driver bridge --internal --label "cjbank.restore-test=$restore_test_token" "$candidate" >/dev/null
    restore_boot_network="$candidate"
    [[ $(docker network inspect "$candidate" --format '{{.Internal}} {{index .Labels "cjbank.restore-test"}}') == "true $restore_test_token" ]] || die 'rede restore invalida'
    boot_network="$candidate"
  fi
  restore_boot_id=$(docker run -d --pull never --network "$boot_network" --read-only --cap-drop ALL --security-opt no-new-privileges --memory 1g --cpus 1 --pids-limit 256 --tmpfs /tmp:rw,nosuid,nodev,size=64m --label "cjbank.restore-test=$restore_test_token" --mount "type=volume,source=$restore_test_volume,target=$target,volume-nocopy" "${flags[@]}" "$img" "${args[@]}")
  docker inspect "$restore_boot_id" | py -c '
import json,sys
c=json.load(sys.stdin)[0]
h=c["HostConfig"]
assert h["NetworkMode"]==sys.argv[3] and not h.get("PortBindings") and not h.get("Privileged")
assert set(c["NetworkSettings"]["Networks"])=={sys.argv[3]}
v=[m for m in c["Mounts"] if m["Type"]=="volume"]
assert len(v)==1 and v[0]["Name"]==sys.argv[1] and v[0]["Destination"]==sys.argv[2]
assert all(m["Type"]!="bind" or not m["RW"] for m in c["Mounts"])
print("PASS: boot isolado sem porta publicada ou volume principal")' "$restore_test_volume" "$target" "$boot_network"
  stamp=$(stat -c %Y "$archive")
  if ! docker run --rm --pull never --network "container:$restore_boot_id" --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --memory 64m --pids-limit 16 --entrypoint python "$PY" -c '
import json,sys,time,urllib.parse,urllib.request
service,port,path,stamp=sys.argv[1:]
base="http://127.0.0.1:"+port
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(path):
    with op.open(base+path,timeout=4) as r:
        assert r.status==200
        return r.read(4*1024*1024)
for _ in range(60):
    try:
        raw=get(path)
        if service=="grafana":
            assert json.loads(raw)["database"]=="ok"
        elif service=="prometheus":
            q=urllib.parse.urlencode({"match[]":"up","start":str(int(stamp)-3600),"end":stamp,"limit":"10"})
            row=json.loads(get("/api/v1/series?"+q))
            assert row["status"]=="success" and row["data"]
        elif service=="loki":
            q=urllib.parse.urlencode({"start":str((int(stamp)-3600)*10**9),"end":str(int(stamp)*10**9)})
            row=json.loads(get("/loki/api/v1/labels?"+q))
            assert row["status"]=="success" and row["data"]
        print("PASS: restored",service,"HTTP readiness and applicable historical data",flush=True)
        break
    except (OSError,ValueError,KeyError,AssertionError):
        time.sleep(2)
else: raise SystemExit("FAIL isolated service readiness/history timeout")' "$service" "$port" "$probe" "$stamp"; then
    restore_boot_diagnose "$restore_boot_id"
    return 1
  fi
  restore_boot_cleanup || die 'cleanup boot isolado falhou'
}
