#!/usr/bin/env bash
# CJ BANK P0-01: reproducible local baseline, never prune containers or volumes.
# Usage: bash scripts/validate-cjbank-baseline.sh [--start] [--deep]
set -Eeuo pipefail

usage() {
  cat <<'HELP'
CJ BANK — baseline da stack HTTPS local
  --start   Inicia/reconstroi os servicos com o instalador oficial antes da auditoria.
            Altera HTTPS local, /etc/hosts, trust CA e aplica migracao aditiva;
            nao apaga volumes, contas ou segredos.
  --deep    Acrescenta testes backend isolados em containers temporarios.
  --help    Mostra estas instrucoes.
Sem opcoes, apenas verifica a stack atual (sem alterar containers ou dados).
HELP
}

start=0
deep=0
for opt in "$@"; do
  case "$opt" in
    --start) start=1 ;;
    --deep) deep=1 ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'Opcao desconhecida: %s\n' "$opt" >&2; usage >&2; exit 2 ;;
  esac
done

if (( EUID == 0 )); then
  echo 'Execute como usuario normal, sem sudo bash (o instalador usa sudo onde necessario).' >&2
  exit 2
fi
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ ! -s infra/.env ]]; then
  echo 'ERRO: infra/.env ausente/vazio. Configure-o antes da validacao; nunca versione segredos.' >&2
  exit 2
fi
for command_name in docker python3 git curl openssl; do
  if ! command -v "$command_name" >/dev/null 2>&1; then
    echo "ERRO: dependencia ausente: $command_name" >&2
    exit 2
  fi
done

if docker info >/dev/null 2>&1; then
  docker_cmd=(docker)
elif command -v sudo >/dev/null 2>&1 && sudo -v && sudo docker info >/dev/null 2>&1; then
  docker_cmd=(sudo docker)
else
  echo 'ERRO: Docker Engine indisponivel ou sem permissao para o usuario.' >&2
  exit 2
fi
"${docker_cmd[@]}" compose version >/dev/null

umask 077
state_base="${CJ_BASELINE_OUTDIR:-${XDG_STATE_HOME:-$HOME/.local/state}/cjbank-baseline}"
mkdir -p -- "$state_base"
chmod 700 -- "$state_base"
report_dir="$(mktemp -d "$state_base/auditoria-$(date -u +%Y%m%d-%H%M%S)-XXXXXX")"
sha="$(git rev-parse HEAD)"
branch="$(git branch --show-current)"
if [[ -n "$(git status --porcelain)" ]]; then dirty='sim'; else dirty='nao'; fi
printf 'CJ BANK | SHA: %s | branch: %s | alteracoes locais: %s\n' "$sha" "${branch:-detached}" "$dirty"
printf 'Relatorios locais privados: %s\n' "$report_dir"

if (( start == 1 )); then
  echo 'Iniciando os componentes com scripts/up-cjbank-local.sh...'
  if ! bash scripts/up-cjbank-local.sh > "$report_dir/inicializacao.log" 2>&1; then
    echo 'FAIL: inicializacao. Ultimas linhas (podem conter diagnosticos do ambiente):' >&2
    tail -n 35 "$report_dir/inicializacao.log" >&2
    echo "Log privado completo: $report_dir/inicializacao.log" >&2
    exit 1
  fi
  echo 'PASS: inicializador oficial concluiu; iniciando auditoria.'
fi

set +e
CJ_DEEP="$deep" bash scripts/validate-cjbank-total.sh > "$report_dir/auditoria.log" 2>&1
audit_rc=$?
set -e

summary="$(grep -E '^PASS: [0-9]+ \| FAIL: [0-9]+ \| WARN: [0-9]+ \| SKIP: [0-9]+$' \
  "$report_dir/auditoria.log" | tail -n 1 || true)"
project="$(sed -n 's/^Projeto Docker efetivo: //p' "$report_dir/auditoria.log" | tail -n 1)"
source_tsv="$(sed -n 's/^Resumo: //p' "$report_dir/auditoria.log" | tail -n 1)"
if [[ "$source_tsv" == /tmp/cjbank-validacao-*/resultados.tsv && -f "$source_tsv" ]]; then
  cp -- "$source_tsv" "$report_dir/resultados.tsv"
fi

if (( audit_rc == 0 )); then
  result='PASS na auditoria automatica (verificar WARN/SKIP e testes de navegador separadamente)'
else
  result="FAIL na auditoria automatica (exit=$audit_rc)"
fi
{
  printf '# CJ BANK — baseline de validacao\n\n'
  printf -- '- SHA: `%s`\n' "$sha"
  printf -- '- Branch: `%s`\n' "${branch:-detached}"
  printf -- '- Alteracoes locais: %s\n' "$dirty"
  printf -- '- Data UTC: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  printf -- '- Projeto Compose: `%s`\n' "${project:-nao identificado}"
  printf -- '- Inicializacao solicitada: %s\n' "$start"
  printf -- '- Testes backend isolados solicitados: %s\n' "$deep"
  printf -- '- Resultado: %s\n' "$result"
  printf -- '- Contadores: %s\n\n' "${summary:-indisponiveis (auditoria interrompida)}"
  printf 'Observacao: healthchecks, APIs e painel de metricas nao substituem E2E real em navegador, NFC fisico ou disaster recovery.\n'
} > "$report_dir/resultado.md"

printf '\n===== RESULTADO P0-01 =====\n'
printf '%s\n' "$result"
printf '%s\n' "${summary:-Sem contadores finais: auditoria interrompida}"
printf 'Projeto Compose: %s\n' "${project:-nao identificado}"
printf 'Ultimas verificacoes:\n'
tail -n 22 "$report_dir/auditoria.log"
printf '\nRelatorio resumido: %s/resultado.md\n' "$report_dir"
printf 'Logs completos:    %s/auditoria.log\n' "$report_dir"
exit "$audit_rc"
