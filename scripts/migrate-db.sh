#!/usr/bin/env bash
# Apply the idempotent SQL files to an existing Compose database.
# Run from the repository root after configuring infra/.env:
#   bash scripts/migrate-db.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

POSTGRES_USER="${POSTGRES_USER:-bank_admin}"
POSTGRES_DB="${POSTGRES_DB:-banco_aurora}"

for migration in db/init/*.sql; do
  printf 'Applying %s\n' "$migration"
  docker compose -f infra/docker-compose.yml exec -T db \
    psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f - < "$migration"
done

printf 'Database migrations applied.\n'
