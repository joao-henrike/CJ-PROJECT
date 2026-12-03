# Sourced by scripts/cjbank.sh. Host only orchestrates Docker/Git and file IO.
# Dumps are private, and never restored into a running project database.
recovery_files=(mariadb.sql zabbix.dump maria-tables.tsv pg-tables.tsv source.tsv head.txt)
recovery_source(){
  local svc="$1" cid
  cid=$(main_dc ps -q "$svc")
  [[ "$cid" =~ ^[0-9a-f]{12,64}$ ]] || die "esperado um unico container: $svc"
  [[ $(docker inspect "$cid" --format '{{.State.Status}} {{.State.Health.Status}}') == 'running healthy' ]] || die "banco nao saudavel: $svc"
  docker inspect "$cid" --format '{{.Id}}'
}
recovery_maria_tables(){
  docker exec "$1" sh -ec 'export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"; exec mariadb --protocol=socket -uroot --database="$MARIADB_DATABASE" -BN -e "SELECT TABLE_NAME,TABLE_TYPE FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() ORDER BY TABLE_NAME"'
}
recovery_pg_tables(){
  docker exec "$1" sh -ec 'export PGPASSWORD="$POSTGRES_PASSWORD"; exec psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -v ON_ERROR_STOP=1 -c "SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname=chr(112)||chr(117)||chr(98)||chr(108)||chr(105)||chr(99) ORDER BY tablename"'
}
recovery_backup(){
  local d a b mi pi schema
  a=$(recovery_source db); b=$(recovery_source zabbix-db)
  mi=$(docker inspect "$a" --format '{{.Image}}')
  pi=$(docker inspect "$b" --format '{{.Image}}')
  schema=$(docker exec "$a" sh -ec 'printf "%s\n" "$MARIADB_DATABASE"')
  [[ "$schema" =~ ^[a-zA-Z][a-zA-Z0-9_]{0,63}$ ]] || die 'nome de schema invalido'
  d=$(mktemp -d "$STATE/backup-XXXXXXXX")
  note "Backup privado em andamento: $d"
  printf '%s\n' "$a" "$b" "$mi" "$pi" "$schema" > "$d/source.tsv"
  git rev-parse HEAD > "$d/head.txt"
  recovery_maria_tables "$a" > "$d/maria-tables.tsv"
  recovery_pg_tables "$b" > "$d/pg-tables.tsv"
  docker exec "$a" sh -ec 'export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"; exec mariadb-dump -uroot --single-transaction --quick --routines --events --triggers --databases "$MARIADB_DATABASE"' > "$d/mariadb.sql"
  docker exec "$b" sh -ec 'export PGPASSWORD="$POSTGRES_PASSWORD"; exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --lock-wait-timeout=10s' > "$d/zabbix.dump"
  [[ "$(recovery_source db)" == "$a" && "$(recovery_source zabbix-db)" == "$b" ]] || die 'bancos mudaram durante o backup'
  recovery_maria_tables "$a" | cmp - "$d/maria-tables.tsv" || die 'schema MariaDB mudou durante dump'
  recovery_pg_tables "$b" | cmp - "$d/pg-tables.tsv" || die 'schema PostgreSQL mudou durante dump'
  local f
  for f in "${recovery_files[@]}"; do [[ -s "$d/$f" ]] || die "arquivo vazio: $f"; done
  (cd "$d"; sha256sum "${recovery_files[@]}" > SHA256SUMS; sha256sum -c --strict SHA256SUMS)
  note "PASS: backup logico com manifesto e imagens de origem"
  note "BACKUP=$d"
  note 'LIMIT: nao inclui roles globais, volumes, CA, segredos ou consistencia entre os dois bancos'
}
recovery_isolated(){
  local cid="$1" datadir="$2"
  docker inspect "$cid" | py -c '
import json,sys
c=json.load(sys.stdin)[0]; h=c["HostConfig"]
assert h["NetworkMode"]=="none" and not h.get("Privileged") and not h.get("PortBindings")
assert not any(m["Type"] in ("bind","volume") for m in c["Mounts"])
assert sys.argv[1] in h["Tmpfs"]
assert c["Config"]["Labels"].get("cjbank.recovery")=="isolated"
print("PASS: container descartavel, sem rede, sem volumes ou binds")' "$datadir"
}
recovery_wait(){
  local cid="$1" kind="$2" i
  for i in {1..90}; do
    if [[ "$kind" == maria ]]; then
      if docker exec "$cid" sh -ec 'test "$(cat /proc/1/comm)" = mariadbd && MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb -uroot -N -e "SELECT 1"' >/dev/null 2>&1; then return 0; fi
    else
      if docker exec "$cid" sh -ec 'test "$(cat /proc/1/comm)" = postgres && pg_isready -U restore_lab -d restore_lab' >/dev/null 2>&1; then return 0; fi
    fi
    sleep 2
  done
  die "timeout de inicializacao isolada: $kind"
}
recovery_cleanup(){
  local cid
  for cid in "${restore_maria:-}" "${restore_pg:-}"; do
    if [[ "$cid" =~ ^[0-9a-f]{64}$ ]] &&
      [[ $(docker inspect "$cid" --format '{{index .Config.Labels "cjbank.recovery"}}' 2>/dev/null) == isolated ]]; then
      docker rm -f "$cid" >/dev/null || note "REVIEW: cleanup do container isolado falhou: $cid"
    fi
  done
  if [[ -n "${restore_env:-}" ]]; then rm -f -- "$restore_env"; fi
}
recovery_check(){
  local d f mi pi schema orig_a orig_b password a b started mode="${2:-basic}"
  [[ "$mode" == basic || "$mode" == roles ]] || die 'modo recovery invalido'
  d=$(realpath -e "${1:?pasta BACKUP gerada pelo comando backup}")
  [[ "$(dirname "$d")" == "$STATE" && "$(basename "$d")" =~ ^backup-[A-Za-z0-9]+$ && -d "$d" ]] || die 'backup fora do estado privado'
  for f in "${recovery_files[@]}" SHA256SUMS; do
    [[ -f "$d/$f" && ! -L "$d/$f" && -s "$d/$f" ]] || die "backup incompleto ou formato legado: $f"
  done
  (cd "$d"; sha256sum "${recovery_files[@]}" | cmp - SHA256SUMS; sha256sum -c --strict SHA256SUMS)
  mapfile -t source < "$d/source.tsv"
  [[ "${#source[@]}" == 5 ]] || die 'manifesto invalido'
  orig_a="${source[0]}"; orig_b="${source[1]}"; mi="${source[2]}"; pi="${source[3]}"; schema="${source[4]}"
  [[ "$orig_a" =~ ^[0-9a-f]{64}$ && "$orig_b" =~ ^[0-9a-f]{64}$ && "$mi" =~ ^sha256:[0-9a-f]{64}$ && "$pi" =~ ^sha256:[0-9a-f]{64}$ && "$schema" =~ ^[a-zA-Z][a-zA-Z0-9_]{0,63}$ ]] || die 'manifesto invalido'
  cached "$mi"; cached "$pi"
  a=$(recovery_source db); b=$(recovery_source zabbix-db)
  restore_maria=''; restore_pg=''
  restore_env=$(mktemp "$STATE/restore-env-XXXXXXXX")
  trap 'recovery_cleanup' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  password=$(py -c 'import secrets; print(secrets.token_hex(32))')
  printf 'MARIADB_ROOT_PASSWORD=%s\nPOSTGRES_PASSWORD=%s\nPOSTGRES_USER=restore_lab\nPOSTGRES_DB=restore_lab\n' "$password" "$password" > "$restore_env"
  unset password
  started=$(date +%s)
  restore_maria=$(docker run -d --pull never --network none --label cjbank.recovery=isolated --memory 1536m --cpus 1.5 --tmpfs /var/lib/mysql:rw,size=1g --tmpfs /docker-entrypoint-initdb.d:rw,size=1m --env-file "$restore_env" "$mi" --event-scheduler=OFF)
  recovery_isolated "$restore_maria" /var/lib/mysql
  recovery_wait "$restore_maria" maria
  [[ $(docker exec "$restore_maria" sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb -uroot -BN -e "SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME NOT IN (\"mysql\",\"information_schema\",\"performance_schema\",\"sys\")"') == 0 ]] || die 'MariaDB restore nao esta vazio'
  docker exec -i "$restore_maria" sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb -uroot' < "$d/mariadb.sql"
  docker exec "$restore_maria" sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb -uroot -BN --database="$1" -e "SELECT TABLE_NAME,TABLE_TYPE FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() ORDER BY TABLE_NAME"' sh "$schema" | cmp - "$d/maria-tables.tsv"
  docker exec -i "$restore_maria" sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb -uroot -BN --database="$1"' sh "$schema" <<'SQL' | py -c 'import sys
rows=[x.rstrip("\n").split("\t") for x in sys.stdin if x.strip()]
assert len(rows)==7 and all(int(v)==0 for _,v in rows)
for k,v in rows: print(k,v)
print("PASS: sete invariantes do ledger restaurado")'
START TRANSACTION READ ONLY;
SELECT 'negative',COUNT(*) FROM accounts WHERE balance_cents<0;
SELECT 'invalid_reserved',COUNT(*) FROM accounts WHERE blocked_balance_cents<0 OR blocked_balance_cents>balance_cents;
SELECT 'invalid_amount',COUNT(*) FROM transactions WHERE amount_cents<=0;
SELECT 'same_source_dest',COUNT(*) FROM transactions WHERE source_account_id IS NOT NULL AND source_account_id=dest_account_id;
SELECT 'orphan_source',COUNT(*) FROM transactions t LEFT JOIN accounts a ON a.id=t.source_account_id WHERE t.source_account_id IS NOT NULL AND a.id IS NULL;
SELECT 'orphan_dest',COUNT(*) FROM transactions t LEFT JOIN accounts a ON a.id=t.dest_account_id WHERE t.dest_account_id IS NOT NULL AND a.id IS NULL;
SELECT 'duplicate_idempotency',COUNT(*) FROM (SELECT source_account_id,idempotency_key FROM transactions WHERE source_account_id IS NOT NULL AND idempotency_key IS NOT NULL GROUP BY source_account_id,idempotency_key HAVING COUNT(*)>1) d;
COMMIT;
SQL
  note 'PASS: MariaDB importado, inventario de tabelas e ledger conferidos'
  if [[ "$mode" == roles ]]; then recovery_roles_compare_maria "$a" "$restore_maria" "$schema"; fi
  docker rm -f "$restore_maria" >/dev/null
  restore_maria=''
  restore_pg=$(docker run -d --pull never --network none --label cjbank.recovery=isolated --memory 768m --cpus 1 --tmpfs /var/lib/postgresql/data:rw,size=1g --tmpfs /secrets:rw,nosuid,nodev,noexec,size=1m,mode=0700 --env-file "$restore_env" "$pi")
  recovery_isolated "$restore_pg" /var/lib/postgresql/data
  recovery_wait "$restore_pg" pg
  [[ $(docker exec "$restore_pg" psql -X -U restore_lab -d restore_lab -At -v ON_ERROR_STOP=1 -c "SELECT count(*) FROM pg_catalog.pg_tables WHERE schemaname='public'") == 0 ]] || die 'PostgreSQL restore nao esta vazio'
  docker exec -i "$restore_pg" pg_restore --list < "$d/zabbix.dump" | py -c 'import sys
rows=[x for x in sys.stdin if x.strip() and not x.startswith(";")]
assert rows
print("PASS: arquivo PostgreSQL legivel, objetos:",len(rows))'
  docker exec -i "$restore_pg" pg_restore -U restore_lab -d restore_lab --exit-on-error --single-transaction --no-owner --no-privileges < "$d/zabbix.dump"
  docker exec "$restore_pg" psql -X -U restore_lab -d restore_lab -At -v ON_ERROR_STOP=1 -c "SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='public' ORDER BY tablename" | cmp - "$d/pg-tables.tsv"
  [[ $(docker exec "$restore_pg" psql -X -U restore_lab -d restore_lab -At -v ON_ERROR_STOP=1 -c 'SELECT count(*) FROM pg_index WHERE NOT indisvalid') == 0 ]] || die 'indices invalidos no restore'
  if [[ "$mode" == roles ]]; then recovery_roles_compare_pg "$b" "$restore_pg"; fi
  docker rm -f "$restore_pg" >/dev/null
  restore_pg=''
  [[ "$(recovery_source db)" == "$a" && "$(recovery_source zabbix-db)" == "$b" ]] || die 'bancos principais mudaram durante o teste'
  note 'PASS: PostgreSQL importado, inventario de tabelas e indices conferidos'
  note "PASS: restore logico isolado em $(($(date +%s)-started))s; bancos principais preservados"
  if [[ "$mode" == roles ]]; then
    note 'LIMIT: roles dos tres usuarios conhecidos reconstruidas; nao preserva roles/globals arbitrarios, ownership completo, ACLs de outros objetos ou RPO/RTO.'
  else
    note 'LIMIT: nao comprova recuperacao integral, RPO/RTO, roles/grants ou volumes'
  fi
}
