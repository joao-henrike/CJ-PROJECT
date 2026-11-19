#!/usr/bin/env bash
# CJ BANK: start cloudflared INSIDE Compose, never as host daemon.
# Only tls-edge:443 is reachable through this on-demand public test tunnel.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
CA="infra/.local-ca/ca.crt"
CRT="infra/.local-ca/server.crt"
if [[ ! -r "$CA" || ! -r "$CRT" ]]; then
  echo "FAIL: certificados TLS locais não encontrados. Inicialize o HTTPS local." >&2
  exit 1
fi
if ! openssl verify -CAfile "$CA" -verify_hostname cjbank.com "$CRT" >/dev/null; then
  echo "FAIL: CA ou hostname do certificado local não validado." >&2
  exit 1
fi

dc() {
  sudo docker compose --env-file infra/.env --profile https --profile wan \
    -f infra/docker-compose.yml \
    -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml \
    -f infra/docker-compose.pqc.yml \
    -f infra/docker-compose.wan.yml "$@"
}

# O serviço cloudflared está desativado por padrão e nunca inicia o resto da stack.
id="$(dc ps -q tls-edge)"
if [[ -z "$id" || "$(sudo docker inspect -f '{{.State.Health.Status}}' "$id")" != "healthy" ]]; then
  echo "FAIL: tls-edge não está healthy. Inicie o CJ BANK HTTPS antes de publicar o túnel." >&2
  exit 1
fi

echo "PASS: certificado validado e TLS edge healthy."
echo "ATENÇÃO: o endereço trycloudflare.com será público. Use APENAS dados fictícios."
echo "O cloudflared roda no container CJ BANK, sem portas publicadas no host."
dc up -d --no-deps cloudflared
echo "A URL HTTPS temporária aparecerá nos logs abaixo."
echo "Ctrl+C sai dos logs, mas NÃO desliga o túnel."
echo "Para encerrar: bash scripts/stop-cjbank-quick-tunnel.sh"
dc logs --follow --tail=60 cloudflared
