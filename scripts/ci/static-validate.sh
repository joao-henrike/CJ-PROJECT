#!/usr/bin/env bash
set -euo pipefail

required=(
  README.md
  infra/docker-compose.yml
  infra/docker-compose.test.yml
  infra/.env.example
  apps/backend/pyproject.toml
  apps/backend/requirements-test.txt
  apps/backend/run-tests.sh
  apps/backend/Dockerfile.test
  apps/backend/auth-service/Dockerfile
  apps/backend/accounts-api/Dockerfile
  apps/backend/payments-service/Dockerfile
  scripts/smoke-test.sh
  scripts/db/migrate.py
  scripts/db/Dockerfile
  db/migrations/001_init.sql
  db/migrations/002_pix_keys.sql
  db/migrations/003_signup_oauth.sql
  db/migrations/004_idempotency.sql
)
for f in "${required[@]}"; do
  test -f "$f" || { echo "ERRO: arquivo obrigatório ausente: $f" >&2; exit 1; }
done
python3 -m compileall -q apps/backend
bash -n scripts/smoke-test.sh
bash -n scripts/ci/*.sh
sh -n apps/backend/run-tests.sh
while IFS= read -r -d '' f; do node --check "$f"; done < <(find apps -type f -name '*.js' -not -path './.git/*' -print0)
docker compose -f infra/docker-compose.test.yml config --quiet
echo "STATIC VALIDATION OK"
