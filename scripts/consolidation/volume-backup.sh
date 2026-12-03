# Sourced by cjbank.sh. Monitoring only; never stops or copies live SQL databases.
monitor_services=(alloy alertmanager grafana prometheus loki mitre-receiver zabbix-server)
monitor_keys=(alloy_data alertmanager_data grafana_data prometheus_data loki_data mitre_audit_events zabbix_snmptraps zabbix_export)
monitor_owners=(alloy alertmanager grafana prometheus loki mitre-receiver zabbix-server zabbix-server)
monitor_paths=(/var/lib/alloy/data /alertmanager /var/lib/grafana /prometheus /loki /app/output /var/lib/zabbix/snmptraps /var/lib/zabbix/export)
monitor_ids=()
monitor_stopped=()
monitor_volume_tool(){
  local v="$1" command="$2"; shift 2
  docker run --rm -i --pull never --network none --read-only --cap-drop ALL --cap-add DAC_OVERRIDE --security-opt no-new-privileges --user 0:0 --memory 192m --pids-limit 32 --mount "type=volume,source=$v,target=/source,readonly,volume-nocopy" --entrypoint "$command" "$PY" "$@"
}
monitor_preflight(){
  cached "$PY"
  [[ -s "$STATE/persistence.active" && ! -L "$STATE/persistence.active" ]] || die 'homologue persistence-migrate antes'
  monitor_project=$(obs_project)
  [[ "$monitor_project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  monitor_ids=()
  local service id i owner destination key v actual refs bytes available required=0
  for service in "${monitor_services[@]}"; do
    id=$(main_dc ps -q "$service")
    [[ "$id" =~ ^[0-9a-f]{12,64}$ ]] || die "servico unico esperado: $service"
    id=$(docker inspect "$id" --format '{{.Id}}')
    [[ $(docker inspect "$id" --format '{{.State.Status}}') == running ]] || die "servico nao ativo: $service"
    [[ $(docker inspect "$id" --format '{{index .Config.Labels "com.docker.compose.project"}}') == "$monitor_project" ]] || die 'projeto divergente'
    monitor_ids+=("$id")
  done
  for i in "${!monitor_keys[@]}"; do
    key="${monitor_keys[i]}"; owner="${monitor_owners[i]}"; destination="${monitor_paths[i]}"
    v="$monitor_project"_"$key"
    id=$(main_dc ps -q "$owner")
    id=$(docker inspect "$id" --format '{{.Id}}')
    actual=$(persist_mount "$id" "$destination")
    [[ "$actual" == "$v" ]] || die "mount divergente: $key"
    [[ $(docker volume inspect "$v" --format '{{.Driver}} {{index .Labels "com.docker.compose.project"}} {{index .Labels "com.docker.compose.volume"}}') == "local $monitor_project $key" ]] || die "volume nao canonico: $key"
    refs=$(docker ps -q --no-trunc --filter "volume=$v")
    [[ "$refs" == "$id" ]] || die "consumidor ativo inesperado: $key"
    bytes=$(monitor_volume_tool "$v" du -sb /source | awk '{print $1}')
    [[ "$bytes" =~ ^[0-9]+$ ]] || die "tamanho nao confirmado: $key"
    required=$((required + bytes + bytes/5 + 1048576))
    note "PLAN: $key owner=$owner estimated_bytes=$bytes"
  done
  available=$(df -Pk "$STATE" | awk 'NR==2{print $4}')
  [[ "$available" =~ ^[0-9]+$ ]] || die 'espaco livre nao confirmado'
  (( available*1024 > required+268435456 )) || die 'espaco insuficiente para backup com margem'
  note "PASS: oito volumes, sete servicos; estimativa com margem=$required bytes"
  note 'LIMIT: tamanhos estimados com servicos ativos; nao e garantia de espaco durante a copia.'
}
monitor_restart(){
  local i id state failed=0
  for ((i=${#monitor_stopped[@]}-1;i>=0;i--)); do
    id="${monitor_stopped[i]}"
    state=$(docker inspect "$id" --format '{{.State.Status}}' 2>/dev/null) || { failed=1; continue; }
    if [[ "$state" == exited ]]; then
      docker start "$id" >/dev/null || failed=1
    elif [[ "$state" != running ]]; then
      failed=1
    fi
    [[ $(docker inspect "$id" --format '{{.State.Status}}' 2>/dev/null) == running ]] || failed=1
  done
  return "$failed"
}
monitor_exit(){
  local rc=$?
  trap - EXIT
  if ! monitor_restart; then
    note 'CRITICAL: nem todos os containers originais voltaram; verificar docker ps'
    rc=1
  fi
  if ((rc!=0)); then note "REVIEW: backup incompleto ou reinicio nao confirmado: ${monitor_dir:-sem-diretorio}"; fi
  exit "$rc"
}
monitor_backup(){
  [[ "$1" == --confirm ]] || die 'use --confirm; parada temporaria de sete servicos de monitoramento'
  monitor_preflight
  command -v flock >/dev/null || die 'flock necessario'
  [[ ! -L "$STATE/monitor-backup.lock" ]] || die 'lock invalido'
  exec 8>>"$STATE/monitor-backup.lock"
  flock -n 8 || die 'backup de monitoramento em execucao'
  monitor_dir=$(mktemp -d "$STATE/monitor-backup-XXXXXXXX")
  monitor_stopped=()
  local i id key v f
  git rev-parse HEAD > "$monitor_dir/head.txt"
  printf '%s\n' "${monitor_keys[@]}" > "$monitor_dir/volumes.txt"
  printf '%s\n' "${monitor_ids[@]}" > "$monitor_dir/containers.txt"
  trap 'monitor_exit' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  for id in "${monitor_ids[@]}"; do
    monitor_stopped+=("$id")
    docker stop -t 60 "$id" >/dev/null
    [[ $(docker inspect "$id" --format '{{.State.Status}} {{.State.OOMKilled}}') == 'exited false' ]] || die 'parada nao confirmada'
    # Refuse a forced SIGKILL shutdown: consistency is not established.
    [[ $(docker inspect "$id" --format '{{.State.ExitCode}}') != 137 ]] || die 'parada forcada; backup cancelado'
  done
  local -a files=(head.txt volumes.txt containers.txt)
  for key in "${monitor_keys[@]}"; do
    v="$monitor_project"_"$key"; f="$key.tar.gz"
    [[ -z $(docker ps -q --filter "volume=$v") ]] || die "consumidor ativo: $key"
    monitor_volume_tool "$v" tar --format=pax --numeric-owner -C /source -czf - . > "$monitor_dir/$f"
    [[ -s "$monitor_dir/$f" ]] || die 'arquivo vazio'
    monitor_volume_tool "$v" tar --numeric-owner -C /source -dzf - < "$monitor_dir/$f"
    [[ -z $(docker ps -q --filter "volume=$v") ]] || die "consumidor apareceu durante backup: $key"
    files+=("$f")
    note "PASS: arquivo comparado com volume parado: $key"
  done
  (cd "$monitor_dir"; sha256sum "${files[@]}" > SHA256SUMS; sha256sum -c --strict SHA256SUMS)
  monitor_restart || die 'reinicio dos servicos nao confirmado'
  monitor_stopped=()
  trap - EXIT INT TERM
  note "MONITOR_BACKUP=$monitor_dir"
  note 'PASS: oito arquivos de volume comparados e sete containers originais em estado running'
  note 'LIMIT: readiness precisa de auditoria; nao inclui bancos, segredos, CA ou teste de restore de volumes.'
}
