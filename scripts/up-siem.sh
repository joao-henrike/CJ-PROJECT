#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
test -s infra/.env || { echo "infra/.env ausente." >&2; exit 1; }
test -s infra/siem/.env || { echo "Execute scripts/bootstrap-siem.sh primeiro." >&2; exit 1; }
docker compose --env-file infra/.env --env-file infra/siem/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.siem.yml -f infra/docker-compose.security.yml \
  --profile siem up -d --wait grafana wazuh.indexer wazuh.manager wazuh.dashboard
