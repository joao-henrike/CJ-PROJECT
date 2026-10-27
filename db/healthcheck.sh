#!/bin/sh
# Healthcheck de autenticação: valida usuário/senha do banco usados pelas APIs.
# É executado dentro do container db, onde DB_APP_PASSWORD e POSTGRES_DB existem.
set -eu

: "${DB_APP_PASSWORD:?DB_APP_PASSWORD não definido}"
: "${POSTGRES_DB:?POSTGRES_DB não definido}"

result="$(PGPASSWORD="$DB_APP_PASSWORD" psql -h 127.0.0.1 -U bank_app -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -Atqc 'SELECT 1')"
[ "$result" = "1" ]
