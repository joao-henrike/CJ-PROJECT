#!/bin/sh
# Invoked by /bin/sh in postgres-monitor-init. No Compose interpolation.
set -eu
umask 077
path=/secrets/postgres-password
if [ ! -f "$path" ]; then
  tmp=$(mktemp /secrets/.password.XXXXXX)
  od -An -N32 -tx1 /dev/urandom | tr -d ' \n' > "$tmp"
  grep -Eq '^[0-9a-f]{64}$' "$tmp" || exit 1
  mv "$tmp" "$path"
fi
grep -Eq '^[0-9a-f]{64}$' "$path" || exit 1
chown 0:65534 "$path" /secrets
chmod 0440 "$path"
chmod 0750 /secrets
# Refuse to repurpose an existing privileged role.
role_ok=$(psql -XwAt -v ON_ERROR_STOP=1 -c "SELECT NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='cjbank_pg_exporter' AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls OR NOT rolcanlogin OR NOT rolinherit)) AND NOT EXISTS (SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member JOIN pg_roles p ON p.oid=m.roleid WHERE r.rolname='cjbank_pg_exporter' AND (p.rolname <> 'pg_monitor' OR m.admin_option))")
[ "$role_ok" = t ] || { echo "Unexpected existing monitor role"; exit 1; }
psql -Xw -v ON_ERROR_STOP=1 <<'SQL'
SELECT 'CREATE ROLE cjbank_pg_exporter LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='cjbank_pg_exporter')
\gexec
GRANT pg_monitor TO cjbank_pg_exporter;
SQL
# psql encrypts the password client-side; do not pass it in arguments.
secret=$(cat "$path")
if ! printf '%s\n%s\n' "$secret" "$secret" | psql -Xw -v ON_ERROR_STOP=1 -c '\password cjbank_pg_exporter' >/dev/null 2>&1; then
  echo "Monitor credential setup failed"
  exit 1
fi
result=$(PGPASSWORD="$secret" PGUSER=cjbank_pg_exporter psql -XwAt -v ON_ERROR_STOP=1 -c "SELECT pg_has_role(current_user,'pg_monitor','MEMBER')")
unset secret
[ "$result" = t ] || exit 1
echo "PostgreSQL monitor role and connection ready"
