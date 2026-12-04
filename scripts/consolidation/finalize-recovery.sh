# Verify existing recovery evidence; do not regenerate already approved backups.
final_capsule_manifest(){
  local file="$1" dir
  [[ -f "$file" && ! -L "$file" && -s "$file" && $(basename "$file") == recovery.cjcap ]] || die 'capsula invalida'
  dir=$(dirname "$file")
  [[ -f "$dir/SHA256SUMS" && ! -L "$dir/SHA256SUMS" ]] || die 'manifesto da capsula ausente'
  (cd "$dir"; sha256sum recovery.cjcap | cmp - SHA256SUMS; sha256sum -c --strict SHA256SUMS)
}
final_capsule_copy(){
  [[ "$1" == --confirm ]] || die 'use --confirm CAPSULA DESTINO; copia apenas o arquivo cifrado'
  local src dest dir
  src=$(realpath -e "${2:?capsula certificada}")
  dest=$(realpath -e "${3:?destino montado independente}")
  [[ "$(dirname "$(dirname "$src")")" == "$STATE" && "$(basename "$(dirname "$src")")" =~ ^cjbank-recovery-[A-Za-z0-9]+$ ]] || die 'capsula nao pertence ao estado do projeto'
  final_capsule_manifest "$src"
  [[ -d "$dest" && -w "$dest" && "$dest" != / && "$dest" != "$ROOT" && "$dest" != "$ROOT/"* ]] || die 'destino externo invalido'
  [[ $(stat -c %d "$dest") != "$(stat -c %d "$STATE")" ]] || die 'mesmo filesystem; copie para outro dispositivo'
  local bytes available
  bytes=$(stat -c %s "$src"); available=$(df -PB1 "$dest" | awk 'NR==2{print $4}')
  [[ "$available" =~ ^[0-9]+$ ]] && (( available > bytes+16777216 )) || die 'espaco insuficiente no destino'
  dir=$(mktemp -d "$dest/cjbank-recovery-XXXXXXXX")
  cp --reflink=never -- "$src" "$dir/recovery.cjcap"
  cp -- "$(dirname "$src")/SHA256SUMS" "$dir/SHA256SUMS"
  chmod 600 "$dir/recovery.cjcap" "$dir/SHA256SUMS"
  final_capsule_manifest "$dir/recovery.cjcap"
  cmp -s -- "$src" "$dir/recovery.cjcap" || die 'copia nao corresponde a origem'
  sync -f "$dir"
  note "EXTERNAL_CAPSULE=$dir/recovery.cjcap"
  note 'PASS: copia cifrada byte a byte em outro filesystem; origem preservada'
  note 'LIMIT: operador deve confirmar independencia fisica e guardar as frases-senha separadamente'
}
final_reimport_compare(){
  local original="$1" imported="$2" group prefix a b f key
  [[ "$original" =~ ^[A-Za-z0-9]+:[A-Za-z0-9]+:[A-Za-z0-9]+$ && "$imported" =~ ^[A-Za-z0-9]+$ ]] || die 'identificadores invalidos'
  local -a tokens files
  IFS=: read -r -a tokens <<< "$original"
  for group in 0 1 2; do
    case "$group" in
      0) prefix=backup; files=("${recovery_files[@]}") ;;
      1) prefix=monitor-backup; files=(head.txt volumes.txt containers.txt); for key in "${monitor_keys[@]}"; do files+=("$key.tar.gz"); done ;;
      2) prefix=private-backup; files=(bundle.cjenc head.txt) ;;
    esac
    a="$STATE/$prefix-${tokens[group]}"; b="$STATE/$prefix-$imported"
    [[ -d "$a" && ! -L "$a" && -d "$b" && ! -L "$b" ]] || die 'diretorios de origem/importacao ausentes'
    for f in "${files[@]}" SHA256SUMS; do
      [[ -f "$a/$f" && ! -L "$a/$f" && -s "$a/$f" && -f "$b/$f" && ! -L "$b/$f" && -s "$b/$f" ]] || die 'arquivo de backup ausente ou invalido'
      cmp -s -- "$a/$f" "$b/$f" || die "arquivo reimportado diverge: $prefix/$f"
    done
    (cd "$b"; sha256sum "${files[@]}" | cmp - SHA256SUMS; sha256sum -c --strict SHA256SUMS)
    note "PASS: $prefix reimportado, manifesto canonico e bytes identicos a origem"
  done
  note 'PASS: 22/22 arquivos (incluindo manifestos) correspondem aos backups aprovados'
  note 'LIMIT: comparacao de bytes nao substitui inicializacao integral de uma nova stack'
}
