#!/bin/sh
# Operacao privilegiada local: sh scripts/admin-grant-role.sh USUARIO manager|supervisor
set -eu
cd "$(dirname "$0")/.."
username="$1"
role="$2"
case "$username" in ''|*[!a-zA-Z0-9_.-]*) echo "Usuario invalido" >&2; exit 2 ;; esac
case "$role" in manager|supervisor) ;; *) echo "Papel invalido" >&2; exit 2 ;; esac
[ "$(printf %s "$username" | wc -c)" -ge 3 ] || exit 2
[ "$(printf %s "$username" | wc -c)" -le 60 ] || exit 2
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml exec -T db \
 sh -c 'exec env MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb -uroot "$MARIADB_DATABASE"' <<SQL
INSERT INTO staff_roles (user_id,role,enabled)
SELECT id,'$role',TRUE FROM users WHERE username='$username'
ON DUPLICATE KEY UPDATE role=VALUES(role),enabled=TRUE;
SELECT u.id,u.username,s.role,s.enabled
FROM users u JOIN staff_roles s ON s.user_id=u.id WHERE u.username='$username';
SQL
