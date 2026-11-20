#!/usr/bin/env bash
# Stop ONLY the optional WAN connector. Keeps the bank and local HTTPS up.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
sudo docker compose --env-file infra/.env --profile https --profile wan --profile expo-wan \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml \
  -f infra/docker-compose.pqc.yml \
  -f infra/docker-compose.wan.yml stop cloudflared cloudflared-metro
echo "PASS: túneis WAN da API e do Metro encerrados; os demais serviços foram preservados."
