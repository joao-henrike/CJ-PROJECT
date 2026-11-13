#!/bin/sh
# Loaded by the official MariaDB entrypoint on first initialization only.
# Store the monitoring password as hex (openssl rand -hex 32) so SQL quoting is safe.
# Sourced by mariadb docker-entrypoint: do not leak nounset into the parent.
# Every required secret is still validated explicitly below.
set -e

: "${MARIADB_ROOT_PASSWORD:?MARIADB_ROOT_PASSWORD is required}"
: "${ZABBIX_MARIADB_MONITOR_PASSWORD:?ZABBIX_MARIADB_MONITOR_PASSWORD is required}"

case "$ZABBIX_MARIADB_MONITOR_PASSWORD" in
  *[!0-9a-fA-F]*|'')
    echo "ZABBIX_MARIADB_MONITOR_PASSWORD must be non-empty hexadecimal text" >&2
    exit 1
    ;;
esac

mariadb --protocol=socket -uroot --password="$MARIADB_ROOT_PASSWORD" <<SQL
CREATE USER IF NOT EXISTS 'zbx_monitor'@'%' IDENTIFIED BY '$ZABBIX_MARIADB_MONITOR_PASSWORD';
ALTER USER 'zbx_monitor'@'%' IDENTIFIED BY '$ZABBIX_MARIADB_MONITOR_PASSWORD';
GRANT PROCESS, REPLICATION CLIENT, SHOW DATABASES, SHOW VIEW ON *.* TO 'zbx_monitor'@'%';
SQL
