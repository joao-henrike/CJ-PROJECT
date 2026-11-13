#!/bin/sh
# MariaDB entrypoint script; runs after 001_schema.sql on a fresh volume.
# Use a hex secret (openssl rand -hex 32) so SQL quoting is unambiguous.
# Sourced by mariadb docker-entrypoint: do not leak nounset into the parent.
# Every required secret is still validated explicitly below.
set -e

: "${MARIADB_ROOT_PASSWORD:?MARIADB_ROOT_PASSWORD is required}"
: "${MARIADB_DATABASE:?MARIADB_DATABASE is required}"
: "${DB_APP_PASSWORD:?DB_APP_PASSWORD is required}"

case "$DB_APP_PASSWORD" in
  *[!0-9a-fA-F]*|'')
    echo "DB_APP_PASSWORD must be non-empty hexadecimal text" >&2
    exit 1
    ;;
esac
case "$MARIADB_DATABASE" in
  *[!A-Za-z0-9_]*|'')
    echo "MARIADB_DATABASE may contain only letters, numbers and underscore" >&2
    exit 1
    ;;
esac

mariadb --protocol=socket -uroot --password="$MARIADB_ROOT_PASSWORD" <<SQL
CREATE USER IF NOT EXISTS 'bank_app'@'%' IDENTIFIED BY '$DB_APP_PASSWORD';
ALTER USER 'bank_app'@'%' IDENTIFIED BY '$DB_APP_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON $MARIADB_DATABASE.* TO 'bank_app'@'%';
SQL
