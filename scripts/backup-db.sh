#!/usr/bin/env bash
# Create a verified custom-format PostgreSQL backup and prune old backups.
# Run from any directory: bash scripts/backup-db.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/infra/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/infra/docker-compose.yml}"
BACKUP_DIR="${BACKUP_DIR:-$ROOT/backups/postgres}"
KEEP_COUNT="${BACKUP_KEEP_COUNT:-7}"

[[ "$KEEP_COUNT" =~ ^[1-9][0-9]*$ ]] || { echo "BACKUP_KEEP_COUNT must be a positive integer" >&2; exit 2; }
COMPOSE_ARGS=()
if [[ -f "$ENV_FILE" ]]; then COMPOSE_ARGS+=(--env-file "$ENV_FILE"); fi
COMPOSE_ARGS+=(-f "$COMPOSE_FILE")
compose() { docker compose "${COMPOSE_ARGS[@]}" "$@"; }

compose exec -T db sh -ec 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"' >&2
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
umask 077
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup="$BACKUP_DIR/banco-aurora-$stamp.dump"
tmp="$BACKUP_DIR/.banco-aurora-$stamp.dump.tmp.$$"
trap 'rm -f "$tmp"' EXIT

echo "Creating PostgreSQL custom-format backup..." >&2
compose exec -T db sh -ec 'pg_dump -Fc --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$tmp"
[[ -s "$tmp" ]] || { echo "Backup file is empty" >&2; exit 1; }
# Validate the archive with the pg_restore binary from the same database image.
compose exec -T db pg_restore --list < "$tmp" >/dev/null
mv "$tmp" "$backup"
chmod 600 "$backup"
trap - EXIT

mapfile -t old_backups < <(find "$BACKUP_DIR" -maxdepth 1 -type f -name 'banco-aurora-*.dump' -printf '%f\n' | sort -r)
for ((i=KEEP_COUNT; i<${#old_backups[@]}; i++)); do
  rm -f -- "$BACKUP_DIR/${old_backups[$i]}"
done

echo "Verified backup: $backup" >&2
printf '%s\n' "$backup"
