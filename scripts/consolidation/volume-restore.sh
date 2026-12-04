# Sourced by cjbank.sh. Verify archives on temporary, isolated volumes only.
restore_volume_cleanup(){
  if [[ -n "${restore_test_volume:-}" ]]; then
    if [[ $(docker volume inspect "$restore_test_volume" --format '{{index .Labels "cjbank.restore-test"}}' 2>/dev/null) == "$restore_test_token" ]]; then
      docker volume rm "$restore_test_volume" >/dev/null || return 1
    else
      note 'REVIEW: temporary volume ownership not confirmed; not removing'
      return 1
    fi
  fi
}
restore_volumes_exit(){
  local rc=$?
  trap - EXIT
  restore_boot_cleanup || rc=1
  restore_volume_cleanup || rc=1
  exit "$rc"
}
monitor_restore_check(){
  cached "$PY"
  local d f key total mode="${2:-files}" selected="${3:-}"
  if [[ -n "$selected" ]]; then
    [[ "$mode" == boot && "$selected" =~ ^(grafana_data|prometheus_data|loki_data|alertmanager_data)$ ]] || die "servico de boot invalido"
  fi
  [[ "$mode" == files || "$mode" == boot ]] || die 'modo restore invalido'
  d=$(realpath -e "${1:?pasta MONITOR_BACKUP}")
  [[ "$(dirname "$d")" == "$STATE" && "$(basename "$d")" =~ ^monitor-backup-[A-Za-z0-9]+$ ]] || die 'backup fora do estado privado'
  local -a files=(head.txt volumes.txt containers.txt)
  for key in "${monitor_keys[@]}"; do files+=("$key.tar.gz"); done
  for f in "${files[@]}" SHA256SUMS; do
    [[ -f "$d/$f" && ! -L "$d/$f" && -s "$d/$f" ]] || die "arquivo invalido: $f"
  done
  printf '%s\n' "${monitor_keys[@]}" | cmp - "$d/volumes.txt" || die 'inventario divergente'
  (cd "$d"; sha256sum "${files[@]}" | cmp - SHA256SUMS; sha256sum -c --strict SHA256SUMS)
  restore_test_volume=''
  restore_boot_id=''
  restore_boot_network=''
  restore_test_token=$(py -c 'import secrets;print(secrets.token_hex(16))')
  trap 'restore_volumes_exit' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  for key in "${monitor_keys[@]}"; do
    if [[ -n "$selected" && "$selected" != "$key" ]]; then continue; fi
    f="$d/$key.tar.gz"
    # Reject unsafe names, special files and unexpectedly large expansions.
    total=$(py -c '
import sys,tarfile,pathlib
n=0; total=0
with tarfile.open(fileobj=sys.stdin.buffer,mode="r|gz") as t:
    for m in t:
        p=pathlib.PurePosixPath(m.name)
        if p.is_absolute() or ".." in p.parts or not (m.isfile() or m.isdir() or m.issym() or m.islnk()):
            raise ValueError("unsafe archive member")
        if m.issym() or m.islnk():
            p=pathlib.PurePosixPath(m.linkname)
            if p.is_absolute() or ".." in p.parts:
                raise ValueError("unsafe archive link")
        n+=1
        total+=m.size
        if n>500000 or total>2*1024**3:
            raise ValueError("archive exceeds test limits")
assert n>0
print(total)' < "$f")
    [[ "$total" =~ ^[0-9]+$ ]] || die 'tamanho expandido invalido'
    local candidate="cjbank-restoretest-$restore_test_token-$key"
    if docker volume inspect "$candidate" >/dev/null 2>&1; then die 'colisao volume de teste'; fi
    docker volume create --label "cjbank.restore-test=$restore_test_token" "$candidate" >/dev/null
    restore_test_volume="$candidate"
    [[ $(docker volume inspect "$restore_test_volume" --format '{{index .Labels "cjbank.restore-test"}}') == "$restore_test_token" ]] || die 'label de teste divergente'
    docker run --rm -i --pull never --network none --read-only --cap-drop ALL --cap-add DAC_OVERRIDE --cap-add CHOWN --cap-add FOWNER --cap-add FSETID --security-opt no-new-privileges --user 0:0 --memory 192m --pids-limit 32 --mount "type=volume,source=$restore_test_volume,target=/target,volume-nocopy" --entrypoint sh "$PY" -ec '
      test -z "$(ls -A /target)"
      avail=$(df -Pk /target | awk "NR==2{print \$4}")
      test "$((avail*1024))" -gt "$(($1+268435456))"
      exec tar --numeric-owner --same-owner --same-permissions --delay-directory-restore -C /target -xzf -
    ' sh "$total" < "$f"
    monitor_volume_tool "$restore_test_volume" tar --numeric-owner -C /source -dzf - < "$f"
    if [[ "$mode" == boot ]]; then restore_service_boot "$key" "$f"; fi
    restore_volume_cleanup || die 'cleanup do volume de teste falhou'
    restore_test_volume=''
    note "PASS: restored and compared $key (expanded bytes=$total)"
  done
  trap - EXIT INT TERM
  if [[ -n "$selected" ]]; then
    note "PASS: restore e boot isolado selecionado: $selected; demais archives tiveram hashes verificados"
    return 0
  fi
  note 'PASS: oito archives restaurados e comparados em volumes descartaveis, sem alterar servicos ativos'
  if [[ "$mode" == boot ]]; then
    note 'PASS: boot isolado Grafana, Prometheus, Loki e Alertmanager com volumes restaurados'
    note 'LIMIT: imagens ativas atuais, nao certifica stack inteira, plugins/dashboards renderizados, Alloy ou Zabbix restaurados.'
  else
    note 'LIMIT: teste de arquivos, nao boot funcional de Grafana/Loki/Prometheus ou restore integral.'
  fi
}
