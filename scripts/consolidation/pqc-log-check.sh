# Explicit local diagnostic. Emit one clearly marked info event per existing
# accounts-api replica to its Docker log stream. No application error, traffic,
# credential access, restart, user/permission escalation, or financial operation.
obs_pqc_log_check(){
  [[ "$1" == --confirm ]] || die 'use --confirm; grava um marcador diagnostico por replica'
  local project network id token marker started
  local -a ids markers=()
  project=$(obs_project)
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  network="$project"_observability_net
  [[ $(docker network inspect "$network" --format '{{index .Labels "com.docker.compose.project"}}') == "$project" ]] || die 'rede divergente'
  mapfile -t ids < <(main_dc ps -q accounts-api)
  (( ${#ids[@]} >= 2 && ${#ids[@]} <= 4 )) || die 'esperadas 2 a 4 replicas'
  for id in "${ids[@]}"; do
    [[ "$id" =~ ^[0-9a-f]{12,64}$ ]] || die 'id invalido'
    [[ $(docker inspect "$id" --format '{{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.service"}} {{.State.Status}} {{.State.Health.Status}} {{.HostConfig.LogConfig.Type}}') == "$project accounts-api running healthy json-file" ]] || die 'replica ou driver de logs divergente'
  done
  token=$(py -c 'import secrets;print(secrets.token_hex(16))')
  started=$(date +%s)
  for id in "${ids[@]}"; do
    marker="$token-${#markers[@]}"
    # Run as the image's ordinary service user. If the original stdout is
    # inaccessible, stop rather than elevate privileges or modify log files.
    docker exec "$id" python -c '
import datetime,json,os,stat,sys
assert os.geteuid()!=0
fd=os.open("/proc/1/fd/1",os.O_WRONLY|os.O_NONBLOCK)
try:
    assert stat.S_ISFIFO(os.fstat(fd).st_mode)
    raw=(json.dumps({"level":"info","service":"accounts-api","event":"cjbank_log_diagnostic","purpose":"diagnostic-test","marker":sys.argv[1],"timestamp":datetime.datetime.now(datetime.timezone.utc).isoformat()},separators=(",",":"))+"\n").encode()
    assert len(raw)<512 and os.write(fd,raw)==len(raw)
finally: os.close(fd)
print("PASS: diagnostic info marker emitted to existing Docker stdout")' "$marker"
    markers+=("$marker")
  done
  docker run --rm --pull never --network "$network" --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --memory 64m --pids-limit 16 --mount "type=bind,source=$ROOT/scripts/consolidation/pqc-log-check.py,target=/check.py,readonly" --entrypoint python "$PY" /check.py "$project" "$started" "${markers[@]}"
  note 'PASS: Docker -> Alloy -> Loki diagnostic markers from all current accounts-api replicas'
  note 'LIMIT: diagnostic info events are not PQC signing errors; no production signing error was generated'
}
