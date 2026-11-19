#!/usr/bin/env bash
# Launch Expo dev-client in the project Compose with the actual Quick Tunnel API URL.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
url="${1:-}"
python3 - "$url" <<'PY'
import sys
from urllib.parse import urlsplit
u = urlsplit(sys.argv[1])
if (u.scheme != "https" or not u.hostname or
    not u.hostname.lower().endswith(".trycloudflare.com") or
    u.username or u.password or u.port is not None or
    u.query or u.fragment or u.path not in ("", "/")):
    raise SystemExit("FAIL: passe a URL HTTPS trycloudflare.com mostrada pelo cloudflared")
PY
url="${url%/}"
echo "Iniciando Expo/Metro em container do CJ BANK; API: $url"
sudo env EXPO_PUBLIC_API_URL="$url" docker compose \
  --env-file infra/.env --profile https --profile wan --profile mobile \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml \
  -f infra/docker-compose.pqc.yml \
  -f infra/docker-compose.wan.yml \
  up -d --no-deps --force-recreate mobile
echo "Expo em container. Ctrl+C sai dos logs, sem parar o servidor."
sudo docker compose \
  --env-file infra/.env --profile https --profile wan --profile mobile \
  -f infra/docker-compose.yml \
  -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml \
  -f infra/docker-compose.pqc.yml \
  -f infra/docker-compose.wan.yml \
  logs -f --tail=80 mobile
