#!/usr/bin/env bash
# Idempotent additive migration, safe for existing MariaDB volumes.
# Adds missing email columns/index only; never drops tables, accounts or transactions.
set -euo pipefail
cd "$(dirname "$0")/.."
test -s infra/.env || { echo "ERRO: configure infra/.env primeiro" >&2; exit 1; }
test -s db/mariadb/005_email_signup.sql || exit 1

sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml \
  exec -T db sh -ec \
  'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot "$MARIADB_DATABASE"' \
  < db/mariadb/005_email_signup.sql

sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml \
  exec -T db sh -ec \
  'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb --protocol=socket -uroot "$MARIADB_DATABASE" -N -e "SHOW TABLES LIKE '\''email_signup_challenges'\''"' \
  | grep -Fxq email_signup_challenges

echo "PASS: tabela email_signup_challenges pronta; volumes e dados existentes preservados."
