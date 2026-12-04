# R06 closure checks: explicitly scoped to the local CJ Bank project.
obs_prom_image(){
  local id
  id=$(main_dc ps -q prometheus)
  [[ "$id" =~ ^[0-9a-f]{12,64}$ ]] || die 'Prometheus unico esperado'
  docker inspect "$id" --format '{{.Image}}'
}
obs_freshness_plan(){
  local img
  img=$(obs_prom_image); cached "$img"
  # Never rewrite the existing alert rules, including local reviewed changes.
  grep -q 'cjbank_container_identity_info' "$ROOT/monitoring/prometheus/alert-rules.yml" || die 'preservar a regra CPU de identidade local antes da ativacao'
  main_dc -f "$ROOT/infra/docker-compose.freshness.yml" config --quiet
  docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --memory 192m --pids-limit 32 --tmpfs /tmp:rw,nosuid,nodev,size=32m --mount "type=bind,source=$ROOT/monitoring/prometheus/prometheus.yml,target=/etc/prometheus/prometheus.yml,readonly" --mount "type=bind,source=$ROOT/monitoring/prometheus/alert-rules.yml,target=/etc/prometheus/alert-rules.yml,readonly" --mount "type=bind,source=$ROOT/monitoring/prometheus/freshness-rules.yml,target=/etc/prometheus/freshness-rules.yml,readonly" --entrypoint /bin/promtool "$img" check config /etc/prometheus/prometheus.yml
  docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --memory 256m --pids-limit 32 --tmpfs /tmp:rw,nosuid,nodev,size=64m --mount "type=bind,source=$ROOT/monitoring/prometheus/freshness-rules.yml,target=/test/freshness-rules.yml,readonly" --mount "type=bind,source=$ROOT/scripts/consolidation/freshness-test.yml,target=/test/freshness-test.yml,readonly" --entrypoint /bin/promtool "$img" test rules /test/freshness-test.yml
  note 'PASS: freshness rules syntax and fixtures; no live configuration changed'
}
obs_freshness_activate(){
  [[ "$1" == --confirm ]] || die 'use --confirm; Prometheus sera recriado, preservando o volume'
  [[ ! -e "$STATE/freshness.active" ]] || die 'overlay ja ativado'
  obs_freshness_plan
  local id img tag project
  id=$(main_dc ps -q prometheus); img=$(obs_prom_image)
  tag=$(docker inspect "$id" --format '{{.Config.Image}}')
  [[ $(docker image inspect "$tag" --format '{{.Id}}') == "$img" ]] || die 'tag local diverge da imagem ativa'
  project=$(obs_project)
  [[ $(persist_mount "$id" /prometheus) == "$project"_prometheus_data ]] || die 'volume TSDB divergente'
  if main_dc -f "$ROOT/infra/docker-compose.freshness.yml" up -d --no-deps --no-build --pull never --force-recreate prometheus &&
    docker run --rm --pull never --network "$project"_observability_net --read-only --cap-drop ALL --security-opt no-new-privileges --memory 64m --pids-limit 16 --user 65534:65534 --entrypoint python "$PY" -c '
import json,time,urllib.request
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
for _ in range(40):
    try:
        with op.open("http://prometheus:9090/api/v1/rules",timeout=3) as r: d=json.load(r)
        rules={x["name"]:x for g in d["data"]["groups"] for x in g["rules"]}
        assert all(rules[n]["health"]=="ok" for n in ("CJBankAutoscalerSnapshotStale","CJBankIdentitySnapshotStale","ContainerAltoUsoCPU"))
        assert "cjbank_container_identity_info" in rules["ContainerAltoUsoCPU"]["query"]
        print("PASS: freshness and existing identity CPU rules loaded")
        break
    except (OSError,KeyError,AssertionError,ValueError):
        time.sleep(3)
else: raise SystemExit(1)' &&
    [[ $(persist_mount "$(main_dc ps -q prometheus)" /prometheus) == "$project"_prometheus_data ]]; then
    printf '%s\n' "$project" > "$STATE/freshness.active"
    note 'PASS: freshness overlay active; TSDB preserved'
  else
    note 'REVIEW: tentando restaurar configuracao anterior do Prometheus'
    main_dc up -d --no-deps --no-build --pull never --force-recreate prometheus || note 'CRITICAL: rollback nao confirmado'
    return 1
  fi
}
obs_alert_delivery(){
  [[ "$1" == --confirm ]] || die 'use --confirm; grava dois eventos diagnosticos no MITRE'
  local id project reload=0
  case "${2:-}" in
    "") ;;
    --reload-config) reload=1 ;;
    *) die 'opcao de diagnostico invalida' ;;
  esac
  project=$(obs_project)
  id=$(main_dc ps -q mitre-receiver)
  [[ "$id" =~ ^[0-9a-f]{12,64}$ ]] || die 'receiver unico esperado'
  [[ $(docker inspect "$id" --format '{{.State.Health.Status}}') == healthy ]] || die 'receiver nao saudavel'
  [[ $(persist_mount "$id" /app/output) == "$project"_mitre_audit_events ]] || die 'volume auditoria divergente'
  local am
  am=$(main_dc ps -q alertmanager)
  [[ "$am" =~ ^[0-9a-f]{12,64}$ ]] || die 'Alertmanager unico esperado'
  docker inspect "$am" | py -c '
import json,sys
c=json.load(sys.stdin)[0]
m=[x for x in c["Mounts"] if x["Destination"]=="/etc/alertmanager/alertmanager.yml"]
assert len(m)==1 and m[0]["Type"]=="bind" and not m[0]["RW"] and m[0]["Source"]==sys.argv[1]
cmd=c["Config"]["Cmd"] or []
assert "--config.file=/etc/alertmanager/alertmanager.yml" in cmd or not any(x.startswith("--config.file") for x in cmd)
' "$ROOT/monitoring/alertmanager/alertmanager.yml" || die 'configuracao Alertmanager divergente'
  docker exec "$id" python -c "$(cat "$ROOT/scripts/consolidation/alert-delivery-test.py")" --selftest
  docker exec "$am" cat /etc/alertmanager/alertmanager.yml |
    docker exec -i -e "CJBANK_DIAGNOSTIC_RELOAD=$reload" -e "CJBANK_ALERT_VALIDATE_ONLY=${CJBANK_ALERT_VALIDATE_ONLY:-0}" "$id" python -c "$(cat "$ROOT/scripts/consolidation/alert-delivery-test.py")"
}

worker_dc(){
  [[ -f "$STATE/worker-runtime.env" && ! -L "$STATE/worker-runtime.env" ]] || die 'worker nao preparado'
  main_dc --env-file "$STATE/worker-runtime.env" -f "$ROOT/infra/docker-compose.autoscale-worker.yml" --profile autoscale-worker "$@"
}
worker_active(){
  local project
  project=$(obs_project)
  [[ -n $(docker ps -q --filter "label=com.docker.compose.project=$project" --filter 'label=com.docker.compose.service=autoscale-worker') ]]
}
worker_start(){
  [[ "$1" == --confirm ]] || die 'use --confirm para iniciar worker dry-run'
  [[ $(id -u) != 0 ]] || die 'execute como usuario normal'
  cached "$PY"
  command -v flock >/dev/null || die 'flock necessario'
  local lock="${TMPDIR:-/tmp}/cjbank-scale-$(id -u).lock" project
  [[ ! -L "$lock" && ( ! -e "$lock" || ( -f "$lock" && -O "$lock" ) ) ]] || die 'lock invalido'
  exec 9>>"$lock"
  flock -n 9 || die 'publicador anterior em execucao'
  project=$(obs_project)
  [[ -z $(docker ps -q --filter "label=com.docker.compose.project=$project" --filter 'label=com.docker.compose.service=autoscaler') ]] || die 'autoscaler legado ativo'
  obs_live_preflight
  [[ ! -L "$STATE/worker-input" && ! -L "$STATE/worker-runtime.env" ]] || die 'worker state invalido'
  mkdir -m 700 -p "$STATE/worker-input"
  [[ $(realpath -e "$STATE/worker-input") == "$STATE/worker-input" ]] || die 'worker input invalido'
  [[ "$STATE" != *'$'* && "$STATE" != *$'\n'* && "$STATE" != *"'"* ]] || die 'caminho requer revisao'
  printf "CJ_WORKER_UID=%s\nCJ_WORKER_GID=%s\nCJ_WORKER_INPUT='%s'\n" "$(id -u)" "$(id -g)" "$STATE/worker-input" > "$STATE/worker-runtime.env"
  worker_dc config --format json | py -c '
import json,sys
s=json.load(sys.stdin)["services"]["autoscale-worker"]
assert s["read_only"] and "ALL" in s["cap_drop"] and not s.get("privileged") and not s.get("ports") and not s.get("secrets")
assert set(s.get("environment",{}))=={"PYTHONDONTWRITEBYTECODE","PYTHONUNBUFFERED"}
v={x["target"]:x for x in s["volumes"]}
assert set(v)=={"/policy/autoscale-local.py","/policy/advisor.py","/policy/worker.py","/input","/metrics"}
assert all(x.get("read_only") for k,x in v.items() if k!="/metrics")
assert set(s["networks"])=={"observability_net"}
print("PASS: worker sem socket, portas ou segredos")'
  worker_dc up -d --no-deps --no-build --pull never autoscale-worker
  note 'PASS: worker iniciado; precisa de inventario renovado por autoscale-feed-watch'
}
worker_feed(){
  [[ "$1" == --confirm ]] || die 'use --confirm'
  worker_active || die 'worker nao ativo'
  local tmp
  [[ -d "$STATE/worker-input" && ! -L "$STATE/worker-input" ]] || die 'worker input invalido'
  tmp=$(mktemp "$STATE/worker-input/.capture-XXXXXXXX")
  if bash "$ROOT/scripts/cjbank.sh" autoscale-capture > "$tmp"; then
    mv -f -- "$tmp" "$STATE/worker-input/inventory.json"
    note 'PASS: inventario minimo renovado'
  else
    rm -f -- "$tmp"
    return 1
  fi
}
worker_watch(){
  [[ "$1" == --confirm ]] || die 'use --confirm'
  note 'Feeder CLI foreground: Ctrl+C encerra; worker nunca renova dados vencidos.'
  while worker_active; do
    worker_feed --confirm || note 'REVIEW: inventario nao renovado'
    sleep 15
  done
}
worker_status(){
  worker_dc ps autoscale-worker
  worker_dc logs --tail 15 autoscale-worker
}
worker_stop(){
  [[ "$1" == --confirm ]] || die 'use --confirm'
  worker_dc stop autoscale-worker
  note 'PASS: worker parado; snapshots expiram naturalmente'
}

obs_login_metrics_check(){
  local -a ids
  mapfile -t ids < <(main_dc ps -q auth-service)
  (( ${#ids[@]} > 0 )) || die 'auth-service ausente'
  local image
  image=$(docker inspect "${ids[0]}" --format '{{.Image}}')
  cached "$image"
  docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --memory 128m --pids-limit 32 -e PYTHONDONTWRITEBYTECODE=1 --mount "type=bind,source=$ROOT/apps/backend/auth-service/auth_service/metrics.py,target=/metrics-test.py,readonly" --entrypoint python "$image" -c '
import runpy
from prometheus_client import CollectorRegistry
c=runpy.run_path("/metrics-test.py")["PrometheusAuthMetrics"]
r=CollectorRegistry(); m=c(r)
sample=lambda label:r.get_sample_value("bank_login_attempts_total",{"result":label})
assert sample("success")==0 and sample("failure")==0
m.login_attempt("failure")
assert sample("failure")==1 and sample("success")==0
print("PASS: source login counters exist at zero and increment only on explicit event; no live traffic")'
  note 'LIMIT: teste do fonte em imagem local; requer build e homologacao antes de atualizar replicas'
}
