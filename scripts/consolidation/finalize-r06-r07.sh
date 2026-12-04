# Final consolidated run: independent stages, no false approval for blocked tests.
finalize_r06_r07(){
  [[ "$1" == --confirm ]] || die 'use --confirm CAPSULA ORIGENS IMPORTADO [DESTINO]'
  local capsule="${2:?capsula aprovada}" originals="${3:?tokens SQL:MONITOR:PRIVATE}" imported="${4:?token importado}" destination="${5:-}"
  local report_dir stage rc failures=0 reviews=0
  report_dir=$(mktemp -d "$STATE/closing-r06-r07-XXXXXXXX")
  printf 'head=%s\nstart=%s\n' "$(git rev-parse HEAD)" "$(date -Is)" > "$report_dir/context.txt"
  printf 'stage\tresult\texit\n' > "$report_dir/results.tsv"
  final_step(){
    local step="$1" status code; shift
    note "========== $step =========="
    if bash "$ROOT/scripts/cjbank.sh" "$@" 2>&1 | tee "$report_dir/$step.log"; then
      status=PASS; code=0
    else
      code=$?
      if (( code == 130 || code == 143 )); then
        printf '%s\tINTERRUPTED\t%s\n' "$step" "$code" >> "$report_dir/results.tsv"
        exit "$code"
      elif [[ "$step" == panel-queries && "$code" == 2 ]]; then
        status=REVIEW; reviews=$((reviews+1))
      else
        status=FAIL; failures=$((failures+1))
      fi
    fi
    printf '%s\t%s\t%s\n' "$step" "$status" "$code" >> "$report_dir/results.tsv"
  }
  final_block(){
    printf '%s\tBLOCKED\t-\n' "$1" >> "$report_dir/results.tsv"
    note "BLOCKED: $1 — $2"
    reviews=$((reviews+1))
  }
  # Read-only recovery checks and auth candidate deployment before timer.
  final_step capsule-hash recovery-capsule-hash "$capsule"
  final_step reimport-parity recovery-reimport-compare "$originals" "$imported"
  [[ "$imported" =~ ^[A-Za-z0-9]+$ ]] || die 'token importado invalido'
  final_step recovered-core recovery-core-check --confirm "$STATE/backup-$imported"
  final_step auth-metrics obs-auth-metrics-deploy --confirm
  final_step feeder-start autoscale-feed-timer-start --confirm
  final_step feeder-proof autoscale-feed-timer-status
  final_step prometheus-alert-pipeline obs-alert-pipeline --confirm
  final_step identity obs-live-check
  final_step integrated obs-audit
  final_step functional obs-functional
  final_step loki loki-probe
  final_step panel-queries obs-panel-queries
  if [[ -n "$destination" ]]; then
    final_step independent-copy recovery-capsule-copy --confirm "$capsule" "$destination"
    final_block physical-independence 'confirmar dispositivo fisicamente independente, nao apenas filesystem'
  else
    final_block independent-copy 'nenhum destino externo informado; capsula local preservada'
  fi
  final_block visual-dashboards 'verificar os nove dashboards no navegador; nenhuma captura visual automatica'
  final_block full-disaster-recovery 'restore integral da stack, ownership/ACLs arbitrarias, RPO/RTO e clone limpo ainda exigem ensaio dedicado'
  final_block feeder-boot 'timer depende do gerenciador systemd do usuario; nao habilita linger'
  printf 'end=%s\nfailures=%s\nreviews_or_blockers=%s\n' "$(date -Is)" "$failures" "$reviews" >> "$report_dir/context.txt"
  note '========== RESUMO R06/R07 =========='
  cat "$report_dir/results.tsv"
  note "REPORT=$report_dir"
  note 'LIMIT: PASS refere-se somente aos testes executados. Nenhuma certificacao integral automatica.'
  if (( failures > 0 )); then return 1; fi
  if (( reviews > 0 )); then return 2; fi
}
