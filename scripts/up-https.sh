#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f infra/.env ]]; then echo "Crie infra/.env a partir do exemplo" >&2; exit 1; fi
if [[ ! -s infra/.local-ca/server.crt || ! -s infra/.local-ca/server.key ]]; then
  echo "Gere certificado: bash scripts/dev-ca.sh [IP_LAN]" >&2; exit 1
fi
docker compose version >/dev/null
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml -f infra/docker-compose.security.yml config --quiet
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml -f infra/docker-compose.security.yml up -d --build
echo "HTTPS ativo. HTTP publico removido da configuracao pelo override."
echo "Execute: bash scripts/test-https.sh localhost"
