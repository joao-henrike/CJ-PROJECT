# Sourced by cjbank.sh. Explicit monitoring maintenance only.
persist_dc(){
  main_dc -f "$ROOT/infra/docker-compose.persistence.yml" "$@"
}
persist_mount(){
  docker inspect "$1" --format '{{json .Mounts}}' | py -c '
import json,sys
rows=[m for m in json.load(sys.stdin) if m["Destination"]==sys.argv[1]]
assert len(rows)==1 and rows[0]["Type"]=="volume"
print(rows[0]["Name"])' "$2"
}
persist_recover(){
  local rc=$?
  trap - EXIT
  if (( rc != 0 )); then
    note 'REVIEW: migração interrompida; volumes originais e novos preservados'
    if [[ "$persist_cutover" == 1 ]]; then
      main_dc -f "$persist_dir/rollback.json" up -d --no-deps --no-build --pull never zabbix-server alertmanager ||
        note 'CRITICAL: rollback nao confirmado; usar manifesto privado para recuperacao'
    else
      docker start "$persist_z" "$persist_a" >/dev/null ||
        note 'CRITICAL: reinicio dos containers anteriores nao confirmado'
    fi
    note "Checkpoint: $persist_dir"
  fi
  exit "$rc"
}
persistence_migrate(){
  [[ "$1" == --confirm ]] || die 'use --confirm; haverá interrupcao temporaria de Zabbix Server e Alertmanager'
  cached "$PY"
  local project id service source target destination key i
  project=$(obs_project)
  [[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  [[ ! -e "$STATE/persistence.active" ]] || die 'persistencia ja ativada'
  bash "$ROOT/scripts/cjbank.sh" persistence-plan
  persist_z=$(main_dc ps -q zabbix-server)
  persist_a=$(main_dc ps -q alertmanager)
  [[ "$persist_z" =~ ^[0-9a-f]{12,64}$ && "$persist_a" =~ ^[0-9a-f]{12,64}$ ]] || die 'servicos unicos esperados'
  local -a services=(zabbix-server zabbix-server alertmanager)
  local -a paths=(/var/lib/zabbix/snmptraps /var/lib/zabbix/export /alertmanager)
  local -a keys=(zabbix_snmptraps zabbix_export alertmanager_data)
  local -a originals=() targets=()
  for i in 0 1 2; do
    service="${services[i]}"; destination="${paths[i]}"; key="${keys[i]}"
    if [[ "$service" == zabbix-server ]]; then id=$persist_z; else id=$persist_a; fi
    source=$(persist_mount "$id" "$destination")
    [[ "$source" =~ ^[0-9a-f]{64}$ ]] || die 'esperado volume anonimo original'
    [[ $(docker volume inspect "$source" --format '{{.Driver}}') == local ]] || die 'driver nao local'
    target="$project"_"$key"
    if docker volume inspect "$target" >/dev/null 2>&1; then die "destino ja existe: $target; preservar e revisar"; fi
    originals+=("$source"); targets+=("$target")
  done
  [[ "${originals[0]}" != "${originals[1]}" && "${originals[0]}" != "${originals[2]}" && "${originals[1]}" != "${originals[2]}" ]] || die 'volumes originais repetidos'
  # Require exact existing images; do not migrate and upgrade simultaneously.
  for service in zabbix-server alertmanager; do
    id=$(main_dc ps -q "$service")
    [[ $(docker inspect "$id" --format '{{.State.Status}}') == running ]] || die 'servico nao ativo'
    image=$(docker inspect "$id" --format '{{.Config.Image}}')
    [[ $(docker image inspect "$image" --format '{{.Id}}') == "$(docker inspect "$id" --format '{{.Image}}')" ]] || die 'tag de imagem divergiu'
  done
  persist_dir=$(mktemp -d "$STATE/persistence-XXXXXXXX")
  printf '%s\n' "${originals[@]}" | py -c '
import sys,json
a=sys.stdin.read().splitlines()
keys=("old_snmp","old_export","old_alert")
assert len(a)==3
print(json.dumps({"volumes":{k:{"external":True,"name":v} for k,v in zip(keys,a)},"services":{"zabbix-server":{"volumes":["old_snmp:/var/lib/zabbix/snmptraps","old_export:/var/lib/zabbix/export"]},"alertmanager":{"volumes":["old_alert:/alertmanager"]}}}))' > "$persist_dir/rollback.json"
  main_dc -f "$persist_dir/rollback.json" config --quiet
  # A stopped checkpoint holder prevents old anonymous volumes from becoming unreferenced.
  holder=$(docker create --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --label cjbank.persistence=checkpoint --mount "type=volume,source=${originals[0]},target=/old-snmp,readonly,volume-nocopy" --mount "type=volume,source=${originals[1]},target=/old-export,readonly,volume-nocopy" --mount "type=volume,source=${originals[2]},target=/old-alert,readonly,volume-nocopy" --entrypoint python "$PY" -c 'raise SystemExit(0)')
  printf '%s\n' "$holder" > "$persist_dir/holder.txt"
  persist_cutover=0
  trap 'persist_recover' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  docker stop -t 45 "$persist_z" "$persist_a" >/dev/null
  for i in 0 1 2; do
    source="${originals[i]}"; target="${targets[i]}"; key="${keys[i]}"
    [[ -z $(docker ps -q --filter "volume=$source") ]] || die 'writer ainda ativo'
    docker volume create --label "com.docker.compose.project=$project" --label "com.docker.compose.volume=$key" "$target" >/dev/null
    docker run --rm --pull never --network none --read-only --cap-drop ALL --cap-add DAC_OVERRIDE --cap-add CHOWN --cap-add FOWNER --cap-add FSETID --security-opt no-new-privileges --user 0:0 --memory 128m --pids-limit 32 --mount "type=volume,source=$source,target=/source,readonly,volume-nocopy" --mount "type=volume,source=$target,target=/target,volume-nocopy" --mount "type=bind,source=$ROOT/scripts/consolidation/volume-copy.py,target=/copy.py,readonly" --entrypoint python "$PY" /copy.py
    note "PASS: $key"
  done
  persist_cutover=1
  persist_dc up -d --no-deps --no-build --pull never --force-recreate zabbix-server alertmanager
  for i in 0 1 2; do
    id=$(persist_dc ps -q "${services[i]}")
    [[ -n "$id" && "$(persist_mount "$id" "${paths[i]}")" == "${targets[i]}" ]] || die 'mount novo divergente'
  done
  # Verify readiness from within the existing monitoring network.
  docker run --rm --pull never --network "$project"_observability_net --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --memory 64m --pids-limit 16 --entrypoint python "$PY" -c '
import socket,time,urllib.request
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
for i in range(45):
    try:
        with opener.open("http://alertmanager:9093/-/ready",timeout=3) as r:
            assert r.status==200
        with socket.create_connection(("zabbix-server",10051),timeout=3): pass
        print("PASS: Alertmanager ready e Zabbix Server TCP ativo")
        break
    except (OSError,AssertionError):
        time.sleep(2)
else: raise SystemExit("FAIL: readiness timeout")'
  printf '%s\n' "$persist_dir" > "$STATE/persistence.active"
  trap - EXIT INT TERM
  note "PASS: tres volumes nomeados ativos; originais preservados: $persist_dir"
  note 'LIMIT: Zabbix TCP nao certifica coleta SQL; inicializador PGDATA so muda na proxima recriacao planejada'
}
