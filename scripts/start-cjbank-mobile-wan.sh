#!/usr/bin/env bash
# CJ BANK — Expo SDK 58 without Expo login, ngrok or tools installed on Kali.
# API: existing Cloudflare Quick Tunnel. Metro: second Cloudflare Quick Tunnel.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
api_url="${1:-}"
python3 - "$api_url" <<'PY'
import sys
from urllib.parse import urlsplit
u = urlsplit(sys.argv[1])
if (u.scheme != "https" or not u.hostname or
    not u.hostname.lower().endswith(".trycloudflare.com") or
    u.username or u.password or u.port is not None or
    u.query or u.fragment or u.path not in ("", "/")):
    raise SystemExit("FAIL: informe a URL HTTPS trycloudflare.com da API")
PY
api_url="${api_url%/}"

dc() {
  sudo docker compose --env-file infra/.env \
    --profile https --profile wan --profile mobile --profile expo-wan \
    -f infra/docker-compose.yml \
    -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml \
    -f infra/docker-compose.pqc.yml \
    -f infra/docker-compose.wan.yml "$@"
}

echo "CJ BANK | API pública: $api_url"
echo "Iniciando o segundo Cloudflare Quick Tunnel no próprio Docker (Metro/Expo)..."
# Recriar o túnel gera URL nova e evita reutilizar endereço antigo.
dc up -d --no-deps --force-recreate cloudflared-metro

metro_url=""
for attempt in $(seq 1 40); do
  logs="$(dc logs --no-color --tail=90 cloudflared-metro 2>&1)" || true
  metro_url="$(printf '%s\n' "$logs" | grep -Eom1 'https://[a-z0-9-]+\.trycloudflare\.com' || true)"
  if [[ -n "$metro_url" ]]; then
    break
  fi
  if [[ "$logs" == *"ERR"* && "$logs" == *"failed"* ]]; then
    echo "AVISO: erro do túnel Metro, consultando logs..." >&2
  fi
  sleep 2
done

if [[ -z "$metro_url" ]]; then
  echo "FAIL: túnel Metro não gerou URL pública. Logs:" >&2
  dc logs --tail=60 cloudflared-metro >&2 || true
  dc stop cloudflared-metro >/dev/null || true
  exit 1
fi

if [[ "$metro_url" == "$api_url" ]]; then
  echo "FAIL: URL do Metro coincide com URL da API. Abortando." >&2
  dc stop cloudflared-metro >/dev/null || true
  exit 1
fi

echo "API:   $api_url"
echo "METRO: $metro_url"
echo "Iniciando Expo em modo LAN interno, com proxy público HTTPS do Metro..."
# O ambiente de Compose sobrepõe o .env sem persistir o URL em arquivos/segredos.
sudo env EXPO_PUBLIC_API_URL="$api_url" EXPO_PACKAGER_PROXY_URL="$metro_url" \
  docker compose --env-file infra/.env \
    --profile https --profile wan --profile mobile --profile expo-wan \
    -f infra/docker-compose.yml \
    -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml \
    -f infra/docker-compose.pqc.yml \
    -f infra/docker-compose.wan.yml \
    up -d --no-deps --force-recreate mobile

echo
echo "===== ENDEREÇOS DE TESTE ====="
python3 - "$metro_url" <<'PY'
import sys
from urllib.parse import quote
url = sys.argv[1]
print("Metro HTTPS:", url)
print("Cole esta URL no CJ BANK Development Build:", url)
print("Deep link para Development Build:")
print("exp+cj-bank-mobile://?__expo_url=" + quote(url, safe=""))
PY
echo
echo "Não use Expo Go: NFC exige um Development Build do CJ BANK no aparelho."
echo "Ctrl+C fecha os logs, mas os containers continuam rodando."
echo "Para encerrar os dois túneis: bash scripts/stop-cjbank-quick-tunnel.sh"
dc logs -f --tail=75 mobile
