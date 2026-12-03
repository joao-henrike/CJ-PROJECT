# Read-only inventories and reconstruction of the two MariaDB service
# accounts and the PostgreSQL exporter role. No authentication hashes emitted.
recovery_maria_roles(){
  local id="$1"
  docker exec -i "$id" sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb --protocol=socket -uroot -BN' <<'SQL' | py -c 'import sys
lines=[x.rstrip("\n") for x in sys.stdin if x.strip()]
assert lines
print("\n".join(sorted(lines)))'
SELECT 'account',User,Host,plugin FROM mysql.user WHERE User IN ('bank_app','zbx_monitor');
SELECT 'global',GRANTEE,PRIVILEGE_TYPE,IS_GRANTABLE FROM information_schema.USER_PRIVILEGES WHERE GRANTEE IN (CONCAT(QUOTE('bank_app'),'@',QUOTE('%')),CONCAT(QUOTE('zbx_monitor'),'@',QUOTE('%')));
SELECT 'schema',GRANTEE,TABLE_SCHEMA,PRIVILEGE_TYPE,IS_GRANTABLE FROM information_schema.SCHEMA_PRIVILEGES WHERE GRANTEE IN (CONCAT(QUOTE('bank_app'),'@',QUOTE('%')),CONCAT(QUOTE('zbx_monitor'),'@',QUOTE('%')));
SELECT 'table',GRANTEE,TABLE_SCHEMA,TABLE_NAME,PRIVILEGE_TYPE,IS_GRANTABLE FROM information_schema.TABLE_PRIVILEGES WHERE GRANTEE IN (CONCAT(QUOTE('bank_app'),'@',QUOTE('%')),CONCAT(QUOTE('zbx_monitor'),'@',QUOTE('%')));
SELECT 'column',GRANTEE,TABLE_SCHEMA,TABLE_NAME,COLUMN_NAME,PRIVILEGE_TYPE,IS_GRANTABLE FROM information_schema.COLUMN_PRIVILEGES WHERE GRANTEE IN (CONCAT(QUOTE('bank_app'),'@',QUOTE('%')),CONCAT(QUOTE('zbx_monitor'),'@',QUOTE('%')));
SELECT 'role_memberships',COUNT(*) FROM mysql.roles_mapping WHERE User IN ('bank_app','zbx_monitor');
SELECT 'routine_grants',COUNT(*) FROM mysql.procs_priv WHERE User IN ('bank_app','zbx_monitor');
SQL
}
recovery_pg_roles(){
  local id="$1" mode="$2"
  docker exec -i "$id" sh -ec '
    export PGPASSWORD="$POSTGRES_PASSWORD"
    if [ "$1" = restore ]; then export PGUSER=restore_lab PGDATABASE=restore_lab
    else export PGUSER="$POSTGRES_USER" PGDATABASE="$POSTGRES_DB"; fi
    exec psql -X -At -F "|" -v ON_ERROR_STOP=1
  ' sh "$mode" <<'SQL' | py -c 'import sys
rows=[x.rstrip("\n") for x in sys.stdin if x.strip()]
assert rows
print("\n".join(sorted(rows)))'
SELECT 'role',rolname,rolsuper,rolinherit,rolcreaterole,rolcreatedb,rolcanlogin,rolreplication,rolbypassrls,rolconnlimit FROM pg_roles WHERE rolname='cjbank_pg_exporter';
SELECT 'membership',p.rolname,m.admin_option,m.inherit_option,m.set_option FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member JOIN pg_roles p ON p.oid=m.roleid WHERE r.rolname='cjbank_pg_exporter';
SQL
}
recovery_roles_compare_maria(){
  local source="$1" restored="$2" schema="$3" before after
  before=$(recovery_maria_roles "$source")
  docker exec -i "$restored" sh -ec 'export MARIADB_DATABASE="$1" DB_APP_PASSWORD="$MARIADB_ROOT_PASSWORD"; exec sh -s' sh "$schema" < "$ROOT/db/mariadb/002_app_role.sh" >/dev/null
  docker exec -i "$restored" sh -ec 'export ZABBIX_MARIADB_MONITOR_PASSWORD="$MARIADB_ROOT_PASSWORD"; exec sh -s' < "$ROOT/db/mariadb/003_zabbix_monitor.sh" >/dev/null
  after=$(recovery_maria_roles "$restored")
  [[ "$before" == "$after" ]] || die 'roles/grants MariaDB diferem do contrato reconstruido; revisar sem divulgar hashes'
  [[ $(docker exec "$restored" sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb -h127.0.0.1 -ubank_app -BN --database="$1" -e "SELECT COUNT(*) >= 0 FROM accounts"' sh "$schema") == 1 ]] || die 'login de app restaurado falhou'
  [[ $(docker exec "$restored" sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb -h127.0.0.1 -uzbx_monitor -BN -e "SELECT 1"') == 1 ]] || die 'login de monitor restaurado falhou'
  note 'PASS: dois usuarios de servico MariaDB recriados com senhas descartaveis; grants equivalentes e conexoes verificadas'
}
recovery_roles_compare_pg(){
  local source="$1" restored="$2" before after
  before=$(recovery_pg_roles "$source" live)
  docker exec -u 0 -i "$restored" sh -ec 'export PGHOST=/var/run/postgresql PGUSER=restore_lab PGDATABASE=restore_lab PGPASSWORD="$POSTGRES_PASSWORD"; exec sh -s' < "$ROOT/monitoring/zabbix/postgres-monitor-init.sh" >/dev/null
  after=$(recovery_pg_roles "$restored" restore)
  [[ "$before" == "$after" ]] || die 'role/membership PostgreSQL divergente; revisar contrato'
  note 'PASS: role PostgreSQL exporter reconstruida; flags e membership equivalentes; script verificou login'
}
