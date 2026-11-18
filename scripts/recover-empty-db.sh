#!/usr/bin/env bash
# Explicit recovery for a first initialization that failed BEFORE the schema.
# Does not delete volumes; refuses nonempty application database or existing roles.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "${1:-}" == "--apply" && $# == 1 ]] || {
  echo "Uso: bash scripts/recover-empty-db.sh --apply (somente inicializacao vazia interrompida)" >&2
  exit 2
}
test -f infra/.env
dc() {
  sudo docker compose --env-file infra/.env --profile https \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
# Start only db with the packaged image and do not wait for runtime health.
dc up -d --no-deps --build db
# Retry authenticated root socket query; never print credentials.
for ((i=0; i<30; i++)); do
  if dc exec -T db sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot -N -e "SELECT 1"' >/dev/null 2>&1; then
    break
  fi
  sleep 2
done
dc exec -T db sh -ec '
  query() {
    MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot -D "$MARIADB_DATABASE" -N -e "$1"
  }
  case "$DB_APP_PASSWORD" in *[!0-9a-fA-F]*|"") echo "DB_APP_PASSWORD invalido" >&2; exit 1;; esac
  case "$ZABBIX_MARIADB_MONITOR_PASSWORD" in *[!0-9a-fA-F]*|"") echo "ZABBIX_MARIADB_MONITOR_PASSWORD invalido" >&2; exit 1;; esac
  case "$MARIADB_DATABASE" in *[!A-Za-z0-9_]*|"") echo "MARIADB_DATABASE invalido" >&2; exit 1;; esac
  # Reject any existing application objects/roles. Schema includes demo seed.
  objects="$(query "SELECT (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE()) + (SELECT COUNT(*) FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA=DATABASE()) + (SELECT COUNT(*) FROM information_schema.EVENTS WHERE EVENT_SCHEMA=DATABASE())")"
  roles="$(query "SELECT COUNT(*) FROM mysql.user WHERE User IN (\"bank_app\",\"zbx_monitor\")")"
  if [ "$objects" != 0 ] || [ "$roles" != 0 ]; then
    echo "RECUSADO: banco ou usuarios ja existentes; nao aplicar seed. Use backup e migracao revisada." >&2
    exit 1
  fi
  for f in /docker-entrypoint-initdb.d/001_schema.sql /docker-entrypoint-initdb.d/004_staff_admin.sql /docker-entrypoint-initdb.d/005_email_signup.sql /docker-entrypoint-initdb.d/006_performance_indexes.sql; do
    MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot "$MARIADB_DATABASE" < "$f"
  done
  sh /docker-entrypoint-initdb.d/002_app_role.sh
  sh /docker-entrypoint-initdb.d/003_zabbix_monitor.sh
  sh /usr/local/bin/db-healthcheck.sh
  echo "PASS: schema inicial e usuarios criados; healthcheck de runtime aprovado."
'
echo "Preservado o volume. Execute bash scripts/up-cjbank-local.sh para concluir a subida."
