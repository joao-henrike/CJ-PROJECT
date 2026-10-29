#!/usr/bin/env bash
# Reaplica a estrutura idempotente MariaDB e verifica o banco da aplicação.
# Execute da raiz do repositório após configurar infra/.env.
# Isto NÃO converte nem importa dados de uma base PostgreSQL existente.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -f infra/.env ]]; then
  echo "ERRO: infra/.env ausente; copie infra/.env.example e configure os segredos." >&2
  exit 1
fi

COMPOSE=(docker compose --env-file infra/.env -f infra/docker-compose.yml)
echo "Reaplicando a estrutura idempotente do MariaDB..."
"${COMPOSE[@]}" exec -T db sh -ec 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot "$MARIADB_DATABASE"' < db/mariadb/001_schema.sql
echo "Garantindo usuários de runtime e monitoramento..."
"${COMPOSE[@]}" exec -T db sh /docker-entrypoint-initdb.d/002_app_role.sh
"${COMPOSE[@]}" exec -T db sh /docker-entrypoint-initdb.d/003_zabbix_monitor.sh

echo "Verificando a conexão do usuário de runtime e as tabelas..."
"${COMPOSE[@]}" exec -T db sh -ec '
  MYSQL_PWD="$DB_APP_PASSWORD" mariadb --protocol=tcp -h 127.0.0.1 -u bank_app "$MARIADB_DATABASE" -N -e "SELECT 1" | grep -qx "1"
  tables="$(MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot "$MARIADB_DATABASE" -N -e "SHOW TABLES" | wc -l)"
  [ "$tables" -ge 6 ] || { echo "Número inesperado de tabelas: $tables" >&2; exit 1; }
  echo "MariaDB está acessível; tabelas presentes: $tables"
'

echo "Verificação concluída. Dados PostgreSQL antigos não foram migrados."
