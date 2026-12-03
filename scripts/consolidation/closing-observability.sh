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
  local id project
  project=$(obs_project)
  id=$(main_dc ps -q mitre-receiver)
  [[ "$id" =~ ^[0-9a-f]{12,64}$ ]] || die 'receiver unico esperado'
  [[ $(docker inspect "$id" --format '{{.State.Health.Status}}') == healthy ]] || die 'receiver nao saudavel'
  [[ $(persist_mount "$id" /app/output) == "$project"_mitre_audit_events ]] || die 'volume auditoria divergente'
  docker exec -i "$id" python - < "$ROOT/scripts/consolidation/alert-delivery-test.py"
}
