#!/usr/bin/env bash
# Verifies backup and restore into a temporary database; never overwrites the demo DB.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/infra/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/infra/docker-compose.yml}"
COMPOSE_ARGS=()
if [[ -f "$ENV_FILE" ]]; then COMPOSE_ARGS+=(--env-file "$ENV_FILE"); fi
COMPOSE_ARGS+=(-f "$COMPOSE_FILE")
compose() { docker compose "${COMPOSE_ARGS[@]}" "$@"; }
tmpdir="$(mktemp -d)"
test_db="aurora_restore_test_$(date +%s)_$$"
created=0
cleanup() {
  if [[ "$created" == 1 ]]; then compose exec -T db sh -ec 'dropdb -U "$POSTGRES_USER" --if-exists "$1"' sh "$test_db" >/dev/null 2>&1 || true; fi
  rm -rf "$tmpdir"
}
trap cleanup EXIT

expected="$(compose exec -T db sh -ec 'psql -X -qAt -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM customers"' | tr -d '\r')"
backup_file="$(BACKUP_DIR="$tmpdir" bash "$ROOT/scripts/backup-db.sh")"
[[ -s "$backup_file" ]] || { echo "FAIL: backup archive is missing" >&2; exit 1; }
compose exec -T db sh -ec 'createdb -U "$POSTGRES_USER" "$1"' sh "$test_db"
created=1
compose exec -T db sh -ec 'pg_restore --single-transaction --no-owner --no-acl --exit-on-error -U "$POSTGRES_USER" -d "$1"' sh "$test_db" < "$backup_file"
actual="$(compose exec -T db sh -ec 'psql -X -qAt -U "$POSTGRES_USER" -d "$1" -c "SELECT count(*) FROM customers"' sh "$test_db" | tr -d '\r')"
[[ "$actual" == "$expected" ]] || { echo "FAIL: restored customers count $actual != source count $expected" >&2; exit 1; }
echo "OK: verified backup restored into temporary database; customers=$actual"
