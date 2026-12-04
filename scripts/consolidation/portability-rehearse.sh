# Fresh local Git clone of committed source, never copies working-tree secrets.
# Explicit --build permits ordinary dependency provisioning for the clean core.
# No primary service changes, no WAN, no reuse of production data.
portability_rehearse(){
  [[ "$1" == --confirm ]] || die 'use --confirm [--build] [--ref-local|--ref-published]'
  local build=false selection=local flag
  shift
  for flag in "$@"; do
    case "$flag" in
      --build) build=true ;;
      --ref-local) selection=local ;;
      --ref-published) selection=published ;;
      *) die 'opcao de portabilidade invalida' ;;
    esac
  done
  local d clone head published selected count tracked untracked p
  head=$(git rev-parse HEAD)
  # A single-branch clone may fetch into FETCH_HEAD without maintaining
  # this remote-tracking ref. Do not mistake FETCH_HEAD for a verified branch.
  published=$(git rev-parse --verify --quiet 'refs/remotes/origin/engineering/consolidacao-portabilidade^{commit}' || true)
  [[ "$head" =~ ^[0-9a-f]{40}$ ]] || die 'HEAD invalido'
  if [[ -z "$published" ]]; then
    if [[ "$selection" == published ]]; then
      die 'ref publicada ausente: git fetch origin refs/heads/engineering/consolidacao-portabilidade:refs/remotes/origin/engineering/consolidacao-portabilidade'
    fi
    published=UNKNOWN
    note 'REVIEW: referencia remota nao registrada; ensaio local permitido, publicacao nao certificada'
  else
    [[ "$published" =~ ^[0-9a-f]{40}$ ]] || die 'ref publicada invalida'
  fi
  d=$(mktemp -d "$STATE/portability-XXXXXXXX")
  clone="$d/checkout"
  selected="$head"; [[ "$selection" != published ]] || selected="$published"
  tracked=$(git status --porcelain=v1 -uno | wc -l)
  untracked=$(git ls-files --others --exclude-standard | wc -l)
  printf 'local=%s\npublished=%s\nselected=%s\ntracked_status_lines=%s\nuntracked_files=%s\n' "$head" "$published" "$selected" "$tracked" "$untracked" > "$d/context.txt"
  note "PORTABILITY_REPORT=$d"
  note "SOURCE=$selected mode=$selection"
  note "LOCAL_STATUS tracked_lines=$tracked untracked_files=$untracked"
  if [[ "$published" == UNKNOWN ]]; then
    note 'REVIEW: comparacao com branch remota indisponivel'
  elif git merge-base --is-ancestor "$head" "$published"; then
    note 'PASS: commit local disponivel na referencia remota obtida'
  else
    count=$(git rev-list --count "$published..$head")
    note "REVIEW: $count commits locais nao contidos na branch remota obtida; sem push automatico"
  fi
  # Fetch only the selected commit from the repository's Git object store.
  # The clean checkout contains no ignored or untracked files from the source.
  git -c core.hooksPath=/dev/null init -q "$clone"
  git -C "$clone" -c core.hooksPath=/dev/null -c protocol.file.allow=always fetch --no-tags --depth=1 "$ROOT" "$selected"
  git -C "$clone" -c core.hooksPath=/dev/null checkout --detach FETCH_HEAD
  [[ $(git -C "$clone" rev-parse HEAD) == "$selected" ]] || die 'checkout divergente'
  [[ -z $(git -C "$clone" status --porcelain --untracked-files=all) ]] || die 'checkout nao limpo'
  for p in infra/.env infra/.local-ca/ca.key infra/.local-ca/server.key; do
    [[ ! -e "$clone/$p" && ! -L "$clone/$p" ]] || die 'material privado presente no clone'
    git -C "$clone" check-ignore -q "$p" || die 'material privado nao ignorado no clone'
  done
  note 'PASS: checkout independente do commit selecionado, sem copiar .env ou chaves privadas'
  # Resolve the full local Compose configuration with synthetic credentials.
  # Do not start this configuration: fixed ports/subnets and host exporters
  # belong to the installed workstation, not to a parallel isolated lab.
  p="cjbank-portability-${d##*-}"
  p="${p,,}"
  new_env "$p" > "$d/synthetic.env"
  printf 'CJ_IDENTITY_UID=%s\nCJ_IDENTITY_GID=%s\nCJ_WORKER_UID=%s\nCJ_WORKER_GID=%s\nCJ_WORKER_INPUT=%s\n' "$(id -u)" "$(id -g)" "$(id -u)" "$(id -g)" "$d/worker-input" >> "$d/synthetic.env"
  mkdir -m 700 "$d/worker-input"
  local -a overlays=()
  for flag in docker-compose.yml docker-compose.https.yml docker-compose.security.yml docker-compose.pqc.yml docker-compose.runtime.yml docker-compose.persistence.yml docker-compose.freshness.yml docker-compose.observability.yml docker-compose.identity-live.yml docker-compose.autoscale-worker.yml; do
    [[ -f "$clone/infra/$flag" ]] || die "overlay ausente no clone: $flag"
    overlays+=(-f "$clone/infra/$flag")
  done
  dc -p "$p" --env-file "$d/synthetic.env" "${overlays[@]}" --profile https --profile identity-shadow --profile autoscale-worker config --format json 2>"$d/compose-resolve.log" | py -c '
import json,sys
from pathlib import PurePosixPath
c=json.load(sys.stdin); root=PurePosixPath(sys.argv[1]); expected=sys.argv[2]
assert c["name"]==expected
s=c["services"]
required={"db","frontend","auth-service","accounts-api","payments-service","tls-edge","firewall","gateway","grafana","prometheus","loki","alloy","alertmanager","zabbix-server","zabbix-db","zabbix-web","identity-shadow","autoscale-worker"}
assert required<=set(s)
for k in ("identity-shadow","autoscale-worker"):
    a=s[k]
    assert a["read_only"] and "ALL" in a["cap_drop"] and not a.get("privileged") and not a.get("ports")
    assert all("docker.sock" not in str(v) for v in a.get("volumes",[]))
for key in ("zabbix_snmptraps","zabbix_export","alertmanager_data"):
    assert key in c["volumes"]
for key,v in c.get("volumes",{}).items():
    assert not v.get("external") and v.get("name","").startswith(expected+"_"),"shared volume"
print("PASS: full local Compose model resolves with synthetic configuration and named persistence")
print("DETAIL: services",len(s),"volumes",len(c.get("volumes",{})),"networks",len(c.get("networks",{})))
print("LIMIT: static Compose resolution only; no host exporters, fixed ports, or original credentials activated")
' "$clone" "$p" | tee "$d/compose-summary.log"
  # Use the checked-out controller, never the active tree, for the core.
  if ! "$build"; then
    note 'REVIEW: source build not requested; use --build for isolated core build'
    return 2
  fi
  local clone_state="$clone/.git/cjbank-ops" labname=''
  portability_cleanup(){
    if [[ -s "$clone_state/last-lab" ]]; then
      labname=$(cat "$clone_state/last-lab")
      if [[ "$labname" =~ ^cjbank-lab-[0-9]{14}-[0-9]{5}$ && -f "$clone_state/$labname/compose.json" ]]; then
        bash "$clone/scripts/cjbank.sh" lab-stop "$labname" >> "$d/cleanup.log" 2>&1 || note 'REVIEW: parada do lab nao confirmada'
      fi
    fi
  }
  note 'BUILD: explicit provisionamento de dependencias e imagens pode acessar registries; runtime lab interno'
  (
    trap 'portability_cleanup' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    cd "$clone"
    bash scripts/cjbank.sh static 2>&1 | tee "$d/static.log"
    bash scripts/cjbank.sh lab-build 2>&1 | tee "$d/build.log"
    labname=$(cat "$clone_state/last-lab")
    [[ "$labname" =~ ^cjbank-lab-[0-9]{14}-[0-9]{5}$ ]] || die 'lab invalido'
    bash scripts/cjbank.sh lab-resume "$labname" 2>&1 | tee "$d/e2e.log"
  )
  note 'PASS: isolated core built from clean selected commit and exercised with synthetic E2E suite'
  note 'LIMIT: not full disaster recovery; monitoring model resolved only; original data, TLS trust, mobile, boot and independent copy require separate proof'
}
