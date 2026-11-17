#!/usr/bin/env bash
# Explicit additive migration; no automatic DDL on persistent database.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "${1:-}" == "--apply" ]] || { echo "Use --apply somente apos backup e janela de manutencao."; exit 2; }
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml \
  exec -T db sh -ec 'export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"; exec mariadb --protocol=socket -uroot "$MARIADB_DATABASE"' \
  < db/mariadb/006_performance_indexes.sql
echo "PASS: comandos de indices executados; confirme EXPLAIN e latencia com dados de teste."
