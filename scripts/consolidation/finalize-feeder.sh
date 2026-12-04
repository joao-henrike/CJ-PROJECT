# Optional host orchestration boundary: systemd user timer only calls Docker CLI.
# No socket inside containers, no sudo, no host Python or package installation.
feed_unit_name(){
  local hash
  hash=$(printf '%s' "$ROOT" | sha256sum)
  printf 'cjbank-feed-%s\n' "${hash:0:12}"
}
feed_timer_start(){
  [[ "$1" == --confirm ]] || die 'use --confirm; ativa timer systemd do usuario'
  [[ $(id -u) != 0 ]] || die 'execute como usuario normal'
  command -v systemctl >/dev/null || die 'systemd indisponivel'
  systemctl --user show-environment >/dev/null || die 'gerenciador systemd do usuario indisponivel'
  [[ "$ROOT" =~ ^/[A-Za-z0-9_./-]+$ && "$STATE" =~ ^/[A-Za-z0-9_./-]+$ ]] || die 'caminho exige revisao para unidade systemd'
  local name dir unit current
  name=$(feed_unit_name); dir="$STATE/feed-units"
  [[ ! -L "$dir" ]] || die 'diretorio de units invalido'
  mkdir -p -m 700 "$dir"
  for unit in "$name.service" "$name.timer"; do
    [[ ! -L "$dir/$unit" ]] || die 'unit invalida'
    current=$(systemctl --user show "$unit" -p FragmentPath --value 2>/dev/null || true)
    if [[ -n "$current" ]]; then
      [[ $(realpath -e "$current") == "$dir/$unit" ]] || die 'unit existente pertence a outro projeto'
    fi
  done
  if ! worker_active; then worker_start --confirm; fi
  cat > "$dir/$name.service" <<EOF
[Unit]
Description=CJ Bank sanitized Docker inventory feeder
[Service]
Type=oneshot
WorkingDirectory=$ROOT
ExecStart=/usr/bin/bash $ROOT/scripts/cjbank.sh autoscale-feed --confirm
TimeoutStartSec=40
UMask=0077
EOF
  cat > "$dir/$name.timer" <<EOF
[Unit]
Description=CJ Bank inventory refresh
[Timer]
OnActiveSec=1s
OnUnitInactiveSec=15s
AccuracySec=1s
Unit=$name.service
[Install]
WantedBy=timers.target
EOF
  current=$(systemctl --user show "$name.service" -p FragmentPath --value 2>/dev/null || true)
  if [[ -z "$current" ]]; then systemctl --user link "$dir/$name.service"; fi
  systemctl --user daemon-reload
  systemctl --user enable --now "$dir/$name.timer"
  systemctl --user is-active --quiet "$name.timer"
  note "PASS: timer $name ativo; sem terminal foreground"
  note 'LIMIT: depende da sessao/gerenciador systemd do usuario; nao altera linger ou boot do host'
}
feed_timer_stop(){
  [[ "$1" == --confirm ]] || die 'use --confirm'
  local name current
  name=$(feed_unit_name)
  current=$(systemctl --user show "$name.timer" -p FragmentPath --value)
  [[ -n "$current" && $(realpath -e "$current") == "$STATE/feed-units/$name.timer" ]] || die 'timer do projeto nao localizado'
  systemctl --user disable --now "$name.timer"
  systemctl --user stop "$name.service"
  note 'PASS: feeder agendado parado; worker nao alterado'
}
feed_timer_status(){
  local name project
  name=$(feed_unit_name)
  systemctl --user is-active --quiet "$name.timer" || die 'timer nao ativo'
  systemctl --user show "$name.timer" -p ActiveState -p NextElapseUSecMonotonic
  worker_active || die 'worker nao ativo'
  project=$(obs_project)
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  docker run --rm --pull never --network "$project"_observability_net --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --memory 64m --pids-limit 16 --entrypoint python "$PY" -c '
import json,time,urllib.parse,urllib.request
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(q):
    url="http://prometheus:9090/api/v1/query?"+urllib.parse.urlencode({"query":q})
    with op.open(url,timeout=4) as r: d=json.load(r)
    rows=d["data"]["result"]
    if d["status"]!="success" or len(rows)!=1: raise ValueError("missing or ambiguous")
    return float(rows[0]["value"][1])
base="cjbank_autoscaler_"
previous=0; accepted=0
for _ in range(50):
    try:
        stamp=get(base+"cycle_timestamp_seconds")
        if stamp>previous and 0<=time.time()-stamp<=90 and get(base+"cycle_success")==1 and get(base+"dry_run")==1 and get("count("+base+"evaluation_valid == 1)")==4:
            previous=stamp; accepted+=1
            print("PASS: distinct current autoscaler snapshot",int(stamp),flush=True)
            if accepted>=2: break
    except (OSError,KeyError,ValueError): pass
    time.sleep(4)
else: raise SystemExit("FAIL: two distinct current snapshots not confirmed")'
  note 'PASS: timer ativo e dois snapshots distintos confirmados no Prometheus'
}
