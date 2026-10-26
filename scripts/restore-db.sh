#!/usr/bin/env bash
# Destructive: restore an archive over the configured target database.
# Example: RESTORE_CONFIRM=YES bash scripts/restore-db.sh backups/postgres/file.dump
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/infra/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/infra/docker-compose.yml}"
BACKUP_FILE="${1:-}"
[[ -n "$BACKUP_FILE" ]] || { echo "Usage: $0 PATH_TO_BACKUP.dump" >&2; exit 2; }
[[ -f "$BACKUP_FILE" && -s "$BACKUP_FILE" ]] || { echo "Backup does not exist or is empty: $BACKUP_FILE" >&2; exit 2; }
BACKUP_FILE="$(cd "$(dirname "$BACKUP_FILE")" && pwd)/$(basename "$BACKUP_FILE")"

COMPOSE_ARGS=()
if [[ -f "$ENV_FILE" ]]; then COMPOSE_ARGS+=(--env-file "$ENV_FILE"); fi
COMPOSE_ARGS+=(-f "$COMPOSE_FILE")
compose() { docker compose "${COMPOSE_ARGS[@]}" "$@"; }

# Ensure the input is a readable PostgreSQL custom-format archive before prompting.
compose exec -T db pg_restore --list < "$BACKUP_FILE" >/dev/null
if [[ "${RESTORE_CONFIRM:-}" != "YES" ]]; then
  echo "WARNING: this replaces schema and data in the configured PostgreSQL database." >&2
  echo "A verified backup of the current database is strongly recommended." >&2
  read -r -p "Type RESTORE to continue: " answer
  [[ "$answer" == "RESTORE" ]] || { echo "Restore cancelled." >&2; exit 1; }
fi

compose exec -T db sh -ec 'pg_restore --single-transaction --clean --if-exists --no-owner --no-acl --exit-on-error -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$BACKUP_FILE"
echo "Restore completed. Run application and integrity smoke tests before use." >&2
