# Sourced by cjbank.sh. No plaintext recovery artifact is written to disk.
private_image(){
  local id image
  local -a ids
  mapfile -t ids < <(main_dc ps -q auth-service)
  (( ${#ids[@]} > 0 )) || die 'auth-service ativo necessario para obter imagem criptografica local'
  id="${ids[0]}"
  [[ "$id" =~ ^[0-9a-f]{12,64}$ ]] || die 'container invalido'
  image=$(docker inspect "$id" --format '{{.Image}}')
  [[ "$image" =~ ^sha256:[0-9a-f]{64}$ ]] || die 'imagem invalida'
  cached "$image"
  printf '%s\n' "$image"
}
private_run(){
  local image="$1" mode="$2"; shift 2
  docker run --rm -i --pull never --network none --read-only --cap-drop ALL --cap-add DAC_OVERRIDE --security-opt no-new-privileges --user 0:0 --memory 384m --pids-limit 32 -e PYTHONDONTWRITEBYTECODE=1 --mount "type=bind,source=$ROOT/scripts/consolidation/private-bundle.py,target=/bundle.py,readonly" "$@" --entrypoint python "$image" /bundle.py "$mode"
}
private_inputs(){
  local mode="$1"
  private_run "$private_crypto_image" "$mode" \
    --mount "type=bind,source=$ROOT/infra/.env,target=/private/env,readonly" \
    --mount "type=bind,source=$ROOT/infra/.local-ca,target=/private/ca,readonly" \
    --mount "type=volume,source=$private_project""_mitre_webhook_secret,target=/private/mitre,readonly,volume-nocopy" \
    --mount "type=volume,source=$private_project""_postgres_monitor_secret,target=/private/pg,readonly,volume-nocopy"
}
private_preflight(){
  local p key volume id
  [[ -f infra/.env && ! -L infra/.env && -d infra/.local-ca && ! -L infra/.local-ca ]] || die 'configuracao privada ausente ou symlink'
  for p in infra/.env infra/.local-ca/ca.key infra/.local-ca/server.key; do
    [[ -f "$p" && ! -L "$p" ]] || die 'arquivo privado invalido'
    git check-ignore -q "$p" || die 'arquivo privado nao esta ignorado pelo Git'
    if git ls-files --error-unmatch "$p" >/dev/null 2>&1; then die 'arquivo privado versionado; interromper'; fi
  done
  private_project=$(obs_project)
  [[ "$private_project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || die 'projeto invalido'
  for key in mitre_webhook_secret postgres_monitor_secret; do
    volume="$private_project"_"$key"
    [[ $(docker volume inspect "$volume" --format '{{.Driver}} {{index .Labels "com.docker.compose.project"}} {{index .Labels "com.docker.compose.volume"}}') == "local $private_project $key" ]] || die 'volume privado nao canonico'
    local -a refs
    mapfile -t refs < <(docker ps -q --filter "volume=$volume")
    for id in "${refs[@]}"; do
      docker inspect "$id" --format '{{json .Mounts}}' | py -c '
import json,sys
m=[x for x in json.load(sys.stdin) if x.get("Name")==sys.argv[1]]
assert m and all(not x["RW"] for x in m)' "$volume" || die 'writer de credencial ativo'
    done
  done
  private_crypto_image=$(private_image)
  docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --memory 128m --pids-limit 32 --entrypoint python "$private_crypto_image" -c 'from cryptography.hazmat.primitives.ciphers.aead import AESGCM; from cryptography.hazmat.primitives.kdf.scrypt import Scrypt; from cryptography import x509; assert hasattr(x509.Certificate,"verify_directly_issued_by")'
  note 'PASS: configuracoes ignoradas, volumes privados sem writers ativos, criptografia local disponivel'
  private_inputs diagnose </dev/null
}
private_passphrase(){
  [[ -t 0 && -r /dev/tty ]] || die 'terminal interativo necessario; nao passe senha no comando'
  set +x
  IFS= read -r -s -p 'Frase-senha exclusiva (minimo 16 caracteres): ' private_password </dev/tty || die 'leitura cancelada'
  printf '\n' >&2
  [[ "${#private_password}" -ge 16 && "${#private_password}" -le 1024 ]] || die 'frase-senha invalida'
}
private_backup(){
  [[ "$1" == --confirm ]] || die 'use --confirm para criar bundle criptografado'
  private_preflight
  local private_password='' confirmation='' d
  private_passphrase
  IFS= read -r -s -p 'Confirme a frase-senha: ' confirmation </dev/tty || die 'leitura cancelada'
  printf '\n' >&2
  [[ "$private_password" == "$confirmation" ]] || die 'confirmacao divergente'
  unset confirmation
  d=$(mktemp -d "$STATE/private-backup-XXXXXXXX")
  if ! printf '%s\n' "$private_password" | private_inputs seal > "$d/bundle.cjenc"; then
    unset private_password
    note "REVIEW: bundle nao certificado: $d"
    return 1
  fi
  unset private_password
  [[ -s "$d/bundle.cjenc" ]] || die 'bundle vazio'
  git rev-parse HEAD > "$d/head.txt"
  (cd "$d"; sha256sum bundle.cjenc head.txt > SHA256SUMS; sha256sum -c --strict SHA256SUMS)
  note "PRIVATE_BACKUP=$d"
  note 'PASS: bundle criptografado; nenhuma configuracao em texto claro exportada'
  note 'LIMIT: nao inclui dumps, volumes de historico, roles/globals ou confianca da CA no sistema operacional.'
}
private_check(){
  local d image private_password='' mode="${2:-verify}"
  local -a restore_flags=()
  case "$mode" in
    verify) ;;
    restore-test|tls-test) restore_flags=(--tmpfs /restore:rw,nosuid,nodev,noexec,size=16m,mode=0700 --cap-add CHOWN --cap-add FOWNER --cap-add FSETID) ;;
    *) die 'modo de verificacao invalido' ;;
  esac
  d=$(realpath -e "${1:?pasta PRIVATE_BACKUP}")
  [[ "$(dirname "$d")" == "$STATE" && "$(basename "$d")" =~ ^private-backup-[A-Za-z0-9]+$ ]] || die 'backup fora do estado privado'
  local f
  for f in bundle.cjenc head.txt SHA256SUMS; do [[ -f "$d/$f" && ! -L "$d/$f" && -s "$d/$f" ]] || die 'bundle incompleto'; done
  (cd "$d"; sha256sum bundle.cjenc head.txt | cmp - SHA256SUMS; sha256sum -c --strict SHA256SUMS)
  image=$(private_image)
  private_passphrase
  if ! printf '%s\n' "$private_password" | private_run "$image" "$mode" "${restore_flags[@]}" --mount "type=bind,source=$d/bundle.cjenc,target=/bundle,readonly"; then
    unset private_password
    return 1
  fi
  unset private_password
  if [[ "$mode" == restore-test || "$mode" == tls-test ]]; then
    note 'PASS: restore privado em tmpfs descartavel, sem montagem de configuracoes ativas'
    note 'LIMIT: nao inclui inicializacao funcional dos servicos restaurados'
  else
    note 'PASS: verificacao autenticada sem extrair arquivos ou alterar a instalacao'
  fi
}
