#!/usr/bin/env bash
# Apply only the new migrations to an already initialized Compose database.
# Run from the repository root after configuring infra/.env:
#   bash scripts/migrate-db.sh
# Back up the database first; 004 deliberately stops on duplicate normalized CPFs.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

for migration in db/init/000_app_role.sql db/init/004_idempotency_and_cpf.sql db/init/005_extended_banking.sql; do
  printf 'Applying %s\n' "$migration"
  docker compose --env-file infra/.env -f infra/docker-compose.yml exec -T db sh -c \
    'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$migration"
done

printf 'Database migrations applied.\n'
