#!/bin/sh
# Operacao privilegiada local: sh scripts/admin-revoke-role.sh USUARIO
set -eu
cd "$(dirname "$0")/.."
username="$1"
case "$username" in ''|*[!a-zA-Z0-9_.-]*) echo "Usuario invalido" >&2; exit 2 ;; esac
[ "$(printf %s "$username" | wc -c)" -ge 3 ] || exit 2
[ "$(printf %s "$username" | wc -c)" -le 60 ] || exit 2
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml exec -T db \
 sh -c 'exec env MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb -uroot "$MARIADB_DATABASE"' <<SQL
UPDATE staff_roles SET enabled=FALSE WHERE user_id IN (SELECT id FROM users WHERE username='$username');
DELETE FROM admin_stepups WHERE user_id IN (SELECT id FROM users WHERE username='$username');
SELECT u.username,s.role,s.enabled FROM users u JOIN staff_roles s ON s.user_id=u.id WHERE u.username='$username';
SQL
