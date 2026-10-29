#!/bin/sh
# Healthcheck de autenticação: valida o usuário de runtime que as APIs usam.
set -eu

: "${DB_APP_PASSWORD:?DB_APP_PASSWORD não definido}"
: "${MARIADB_DATABASE:?MARIADB_DATABASE não definido}"

result="$(MYSQL_PWD="$DB_APP_PASSWORD" mariadb --protocol=TCP -h 127.0.0.1 -u bank_app -D "$MARIADB_DATABASE" -N -e 'SELECT 1')"
[ "$result" = "1" ]
