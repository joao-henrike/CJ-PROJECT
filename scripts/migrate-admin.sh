#!/bin/sh
# Idempotente, preserva dados. Nao executar docker compose down -v.
set -eu
cd "$(dirname "$0")/.."
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml exec -T db \
 sh -c 'exec env MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb -uroot "$MARIADB_DATABASE"' \
 < db/mariadb/004_staff_admin.sql
echo "Tabelas de gerencia migradas; nenhum funcionario recebeu privilegios automaticamente."
