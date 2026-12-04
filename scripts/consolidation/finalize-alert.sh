# Temporary Prometheus, no scrape targets, no host ports, no production rule edits.
# The diagnostic alert is uniquely labeled and retained as diagnostic evidence.
final_alert_cleanup(){
  if [[ -n "${test_prom:-}" ]]; then
    if [[ $(docker inspect "$test_prom" --format '{{index .Config.Labels "cjbank.alert-test"}}' 2>/dev/null) == "$token" ]]; then
      docker rm -f "$test_prom" >/dev/null || return 1
    else
      note 'REVIEW: diagnostic container ownership not confirmed'
      return 1
    fi
  fi
}
final_alert_pipeline(){
  [[ "$1" == --confirm ]] || die 'use --confirm; alerta diagnostico via Prometheus temporario'
  CJBANK_ALERT_VALIDATE_ONLY=1 obs_alert_delivery --confirm --reload-config
  local project image receiver token d test_prom='' name
  project=$(obs_project); image=$(obs_prom_image)
  receiver=$(main_dc ps -q mitre-receiver)
  [[ "$receiver" =~ ^[0-9a-f]{12,64}$ && "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto ou receiver invalido'
  token=$(py -c 'import secrets;print(secrets.token_hex(8))')
  name="CJBankPipelineDiagnostic_$token"
  d=$(mktemp -d "$STATE/alert-pipeline-XXXXXXXX")
  # Copy public test config into a readable directory, no secrets.
  chmod 755 "$d"
  cat > "$d/prometheus.yml" <<'EOF'
global:
  scrape_interval: 15s
  evaluation_interval: 5s
alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
rule_files:
  - /test/rules.yml
scrape_configs: []
EOF
  cat > "$d/rules.yml" <<EOF
groups:
  - name: diagnostic
    rules:
      - alert: $name
        expr: vector(1)
        labels:
          severity: info
          asset: cjbank-diagnostic
          purpose: diagnostic-test
        annotations:
          summary: "CJ Bank local pipeline diagnostic only"
EOF
  chmod 644 "$d/prometheus.yml" "$d/rules.yml"
  docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --mount "type=bind,source=$d,target=/test,readonly" --entrypoint /bin/promtool "$image" check config /test/prometheus.yml
  trap 'final_alert_cleanup' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  test_prom=$(docker run -d --pull never --network "$project"_observability_net --read-only --cap-drop ALL --security-opt no-new-privileges --memory 256m --pids-limit 64 --tmpfs /prometheus:rw,nosuid,nodev,size=64m,mode=1777 --tmpfs /tmp:rw,nosuid,nodev,size=16m --label "cjbank.alert-test=$token" --mount "type=bind,source=$d,target=/test,readonly" "$image" --config.file=/test/prometheus.yml --storage.tsdb.path=/prometheus --storage.tsdb.retention.time=1h --web.enable-lifecycle --rules.alert.resend-delay=10s)
  final_alert_wait "$receiver" "$name" firing
  # Make the same alert false, preserving its label identity, then reload only
  # this temporary Prometheus; it will send the resolved notification.
  sed 's/expr: vector(1)/expr: vector(0) == 1/' "$d/rules.yml" > "$d/rules.next"
  chmod 644 "$d/rules.next"; mv -f "$d/rules.next" "$d/rules.yml"
  docker kill --signal HUP "$test_prom" >/dev/null
  final_alert_wait "$receiver" "$name" resolved
  final_alert_cleanup || die 'cleanup do Prometheus diagnostico falhou'
  test_prom=''
  trap - EXIT INT TERM
  chmod 700 "$d"
  note 'PASS: isolated Prometheus -> live Alertmanager -> MITRE firing and resolved'
  note 'LIMIT: teste de uma regra diagnostica; nao certifica todos os alertas ou caminho Zabbix'
}
final_alert_wait(){
  docker exec "$1" python -c '
import json,os,sys,time
from pathlib import Path
p=Path(os.environ.get("MITRE_EVENTS_FILE","/app/output/events.jsonl"))
name,state=sys.argv[1:]
for _ in range(80):
    if p.is_file():
        with p.open("rb") as f:
            for raw in f:
                try: row=json.loads(raw)
                except ValueError: continue
                if row.get("alert_name")==name and row.get("origin")=="alertmanager" and row.get("purpose")=="diagnostic-test" and row.get("status")==state:
                    print("PASS: Prometheus diagnostic "+state+" persisted",flush=True)
                    sys.exit(0)
    time.sleep(2)
raise SystemExit("FAIL: diagnostic delivery not confirmed: "+state)' "$2" "$3"
}
