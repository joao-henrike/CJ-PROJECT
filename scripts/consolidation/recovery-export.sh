# Explicit user-selected independent filesystem. All payloads encrypted before
# writing; no plaintext export and no network. Does not delete source backups.
recovery_capsule_run(){
  local image="$1" mode="$2"; shift 2
  docker run --rm -i --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --memory 384m --pids-limit 32 --mount "type=bind,source=$ROOT/scripts/consolidation/recovery-capsule.py,target=/capsule.py,readonly" "$@" --entrypoint python "$image" /capsule.py "$mode"
}
recovery_export(){
  local local_stage=false
  case "$1" in
    --confirm) ;;
    --local-stage) local_stage=true ;;
    *) die 'uso: recovery-export --confirm DESTINO BACKUP MONITOR_BACKUP PRIVATE_BACKUP' ;;
  esac
  local dest sql mon priv d image private_password='' confirmation=''
  dest=$(realpath -e "${2:?destino em filesystem independente}")
  sql=$(realpath -e "${3:?backup SQL}")
  mon=$(realpath -e "${4:?backup monitoramento}")
  priv=$(realpath -e "${5:?backup privado}")
  if "$local_stage"; then
    [[ "$dest" == "$STATE" ]] || die 'staging local deve permanecer no estado privado'
    note 'REVIEW: capsula local no mesmo disco; nao e backup independente'
  else
    [[ -d "$dest" && -w "$dest" && "$dest" != / && "$dest" != "$ROOT" && "$dest" != "$ROOT/"* ]] || die 'destino externo invalido'
    [[ $(stat -c %d "$dest") != "$(stat -c %d "$STATE")" ]] || die 'destino deve estar em filesystem diferente do repositorio'
  fi
  [[ "$(dirname "$sql")" == "$STATE" && "$(basename "$sql")" =~ ^backup-[A-Za-z0-9]+$ ]] || die 'backup SQL invalido'
  [[ "$(dirname "$mon")" == "$STATE" && "$(basename "$mon")" =~ ^monitor-backup-[A-Za-z0-9]+$ ]] || die 'backup monitoramento invalido'
  [[ "$(dirname "$priv")" == "$STATE" && "$(basename "$priv")" =~ ^private-backup-[A-Za-z0-9]+$ ]] || die 'backup privado invalido'
  local needed avail
  needed=$(du -sb -- "$sql" "$mon" "$priv" | awk '{s+=$1}END{printf "%.0f\n",s+268435456}')
  avail=$(df -PB1 "$dest" | awk 'NR==2{print $4}')
  [[ "$avail" =~ ^[0-9]+$ && "$needed" =~ ^[0-9]+$ ]] && (( avail > needed )) || die 'espaco insuficiente para capsula e margem'
  image=$(private_image)
  note 'Crie uma frase-senha exclusiva para a capsula. A senha do bundle privado interno tambem sera necessaria para recupera-lo.'
  private_passphrase
  IFS= read -r -s -p 'Confirme a frase-senha da capsula: ' confirmation </dev/tty || die 'leitura cancelada'
  printf '\n' >&2
  [[ "$private_password" == "$confirmation" ]] || die 'confirmacao divergente'
  unset confirmation
  d=$(mktemp -d "$dest/cjbank-recovery-XXXXXXXX")
  if ! printf '%s\n' "$private_password" | recovery_capsule_run "$image" seal \
    --mount "type=bind,source=$sql,target=/source/sql,readonly" \
    --mount "type=bind,source=$mon,target=/source/monitor,readonly" \
    --mount "type=bind,source=$priv,target=/source/private,readonly" > "$d/recovery.cjcap"; then
    unset private_password
    note "REVIEW: capsula incompleta: $d"
    return 1
  fi
  if ! printf '%s\n' "$private_password" | recovery_capsule_run "$image" verify --mount "type=bind,source=$d/recovery.cjcap,target=/capsule,readonly"; then
    unset private_password
    note "REVIEW: verificacao falhou: $d"
    return 1
  fi
  unset private_password
  (cd "$d"; sha256sum recovery.cjcap > SHA256SUMS; sha256sum -c --strict SHA256SUMS)
  sync -f "$d"
  recovery_last_capsule="$d/recovery.cjcap"
  note "RECOVERY_CAPSULE=$d/recovery.cjcap"
  if "$local_stage"; then
    note 'PASS: tres backups cifrados e verificados em staging local'
    note 'LIMIT: mesma unidade; nao certifica copia independente nem reinstalacao'
  else
    note 'PASS: tres backups cifrados e verificados em filesystem diferente'
    note 'LIMIT: confirme independencia fisica do dispositivo; reinstalacao integral ainda requer homologacao'
  fi
}
recovery_capsule_check(){
  local f image private_password=''
  f=$(realpath -e "${1:?arquivo recovery.cjcap}")
  [[ -f "$f" && ! -L "$f" && -s "$f" && $(basename "$f") == recovery.cjcap ]] || die 'capsula invalida'
  image=$(private_image)
  private_passphrase
  if ! printf '%s\n' "$private_password" | recovery_capsule_run "$image" verify --mount "type=bind,source=$f,target=/capsule,readonly"; then
    unset private_password; return 1
  fi
  unset private_password
}

recovery_capsule_unpack(){
  [[ "$1" == --confirm ]] || die 'use --confirm; extrai dumps privados apenas para staging, nao restaura stack'
  local f image d token private_password=''
  f=$(realpath -e "${2:?arquivo recovery.cjcap}")
  [[ -f "$f" && -s "$f" && $(basename "$f") == recovery.cjcap ]] || die 'capsula invalida'
  image="${3:-}"
  if [[ -z "$image" ]]; then image=$(private_image); else cached "$image"; fi
  private_passphrase
  d=$(mktemp -d "$STATE/import-XXXXXXXX")
  if ! printf '%s\n' "$private_password" | recovery_capsule_run "$image" unpack --mount "type=bind,source=$f,target=/capsule,readonly" --mount "type=bind,source=$d,target=/target"; then
    unset private_password
    note "REVIEW: staging incompleto, nao utilizar: $d"
    return 1
  fi
  unset private_password
  token="${d##*-}"
  local group name
  for group in sql monitor private; do
    case "$group" in
      sql) name="backup-$token" ;;
      monitor) name="monitor-backup-$token" ;;
      private) name="private-backup-$token" ;;
    esac
    [[ ! -e "$STATE/$name" && ! -L "$STATE/$name" ]] || die 'destino de importacao ja existe'
  done
  mv -T -- "$d/sql" "$STATE/backup-$token"
  mv -T -- "$d/monitor" "$STATE/monitor-backup-$token"
  mv -T -- "$d/private" "$STATE/private-backup-$token"
  rmdir "$d"
  note "BACKUP=$STATE/backup-$token"
  note "MONITOR_BACKUP=$STATE/monitor-backup-$token"
  note "PRIVATE_BACKUP=$STATE/private-backup-$token"
  note 'PASS: tres conjuntos privados reconstruidos; nenhuma instalacao ativa alterada'
}

recovery_export_local(){
  [[ "$1" == --confirm ]] || die 'use --confirm; capsula local nao substitui backup independente'
  recovery_export --local-stage "$STATE" "$2" "$3" "$4"
}

recovery_rehearse(){
  [[ "$1" == --confirm ]] || die 'use --confirm; ensaio criptografado no mesmo disco'
  local recovery_last_capsule=''
  recovery_export_local "$1" "$2" "$3" "$4"
  [[ -n "$recovery_last_capsule" && -s "$recovery_last_capsule" ]] || die 'capsula nao criada'
  local directory
  directory=$(dirname "$recovery_last_capsule")
  (cd "$directory"; sha256sum -c --strict SHA256SUMS)
  note 'Reintroduza a mesma frase-senha da capsula para testar a importacao.'
  recovery_capsule_unpack --confirm "$recovery_last_capsule"
  note 'PASS: ensaio local de exportacao e importacao; copia externa ainda pendente'
}
