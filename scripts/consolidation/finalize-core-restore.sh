# Boot the recovered transaction database with the cached application stack.
# Synthetic runtime credentials; no access to active volumes, ports or networks.
recovered_core_cleanup(){
  if [[ "${P:-}" =~ ^cjbank-lab-[0-9]{14}-[0-9]{5}$ && "${D:-}" == "$STATE/$P" ]]; then
    lab --profile load --profile metrics down >/dev/null 2>&1 || {
      note 'REVIEW: cleanup do lab de recuperacao nao confirmado'
      return 1
    }
  fi
}
recovered_core_check(){
  [[ "$1" == --confirm ]] || die 'use --confirm BACKUP; inicia somente lab descartavel'
  local backup schema id s prepared_lab='' P='' D=''
  backup=$(realpath -e "${2:?backup SQL reimportado}")
  [[ "$(dirname "$backup")" == "$STATE" && "$(basename "$backup")" =~ ^backup-[A-Za-z0-9]+$ ]] || die 'backup SQL fora do estado privado'
  local f
  for f in "${recovery_files[@]}" SHA256SUMS; do
    [[ -f "$backup/$f" && ! -L "$backup/$f" && -s "$backup/$f" ]] || die 'backup incompleto'
  done
  (cd "$backup"; sha256sum "${recovery_files[@]}" | cmp - SHA256SUMS; sha256sum -c --strict SHA256SUMS)
  schema=$(sed -n '5p' "$backup/source.tsv")
  [[ "$schema" == banco_aurora ]] || die 'schema incompatível com lab'
  lab_prepare prepare
  [[ "$prepared_lab" =~ ^cjbank-lab-[0-9]{14}-[0-9]{5}$ ]] || die 'lab nao preparado'
  lab_select "$prepared_lab"
  [[ -z $(docker ps -aq --filter "label=com.docker.compose.project=$P") ]] || die 'lab ja existe'
  [[ -z $(docker volume ls -q --filter "label=com.docker.compose.project=$P") ]] || die 'lab com volume inesperado'
  trap 'recovered_core_cleanup' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  cached "$NGINX"
  for s in db frontend auth-service accounts-api payments-service load-generator; do
    cached "cj-project-$s:latest"
    docker tag "cj-project-$s:latest" "$P-$s:local"
  done
  lab up -d --no-build --pull never --wait --wait-timeout 180 db
  id=$(lab ps -q db)
  [[ "$id" =~ ^[0-9a-f]{12,64}$ ]] || die 'banco lab nao localizado'
  docker inspect "$id" | py -c '
import json,sys
c=json.load(sys.stdin)[0]; h=c["HostConfig"]; p=sys.argv[1]
assert c["Config"]["Labels"]["com.docker.compose.project"]==p
assert c["Config"]["Labels"]["com.docker.compose.service"]=="db"
assert c["State"]["Health"]["Status"]=="healthy"
assert not h.get("PortBindings") and not h.get("Privileged")
assert "/var/lib/mysql" in h["Tmpfs"]
assert not any(m["Type"] in ("volume","bind") for m in c["Mounts"])
assert set(c["NetworkSettings"]["Networks"])=={p+"_data_net"}
print("PASS: recovered database destination is isolated tmpfs")' "$P"
  [[ $(docker network inspect "$P"_data_net --format '{{.Internal}}') == true ]] || die 'rede lab nao interna'
  lab exec -T db sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb -uroot -e "SET GLOBAL event_scheduler=OFF"'
  if ! lab exec -T db sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb -uroot' < "$backup/mariadb.sql" 2>"$D/private-import.log"; then
    die 'importacao do lab falhou; log privado preservado, nao compartilhar SQL'
  fi
  recovery_maria_tables "$id" | cmp - "$backup/maria-tables.tsv" || die 'inventario restaurado diverge'
  ledger
  lab up -d --no-build --pull never --wait --wait-timeout 180 frontend auth-service accounts-api payments-service gateway gateway-standby firewall
  lab_verify
  ledger
  recovered_core_cleanup || die 'cleanup lab falhou'
  trap - EXIT INT TERM
  note 'PASS: backup reimportado iniciou banco e core de APIs isolado; HTTP e ledger verificados'
  note 'LIMIT: imagens cached, credenciais sinteticas, sem CA privada, sem teste de autenticacao dos clientes restaurados, sem boot da stack completa de monitoramento'
}
