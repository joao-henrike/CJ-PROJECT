#!/usr/bin/env bash
# CJ BANK: expose ONLY the local HTTPS tls-edge using a temporary Cloudflare Quick Tunnel.
# Origin TLS validation stays enabled; never print local secrets.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"
CA="$PWD/infra/.local-ca/ca.crt"
CRT="$PWD/infra/.local-ca/server.crt"

if ! command -v cloudflared >/dev/null 2>&1; then
  echo "FAIL: cloudflared não instalado. Consulte https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/" >&2
  exit 1
fi
if [[ ! -r "$CA" || ! -r "$CRT" ]]; then
  echo "FAIL: CA ou certificado local não encontrado/ilegível." >&2
  exit 1
fi
if ! getent ahostsv4 cjbank.com | awk '$1 == "127.0.0.1" { found=1 } END { exit !found }'; then
  echo "FAIL: cjbank.com deve resolver localmente para 127.0.0.1 via /etc/hosts." >&2
  exit 1
fi
if ! openssl verify -CAfile "$CA" -verify_hostname cjbank.com "$CRT" >/dev/null; then
  echo "FAIL: certificado local não valida CA/hostname cjbank.com." >&2
  exit 1
fi
if ! curl --noproxy '*' --fail --silent --show-error --max-time 10 \
    https://cjbank.com/tls-health >/dev/null; then
  echo "FAIL: origem HTTPS local não responde com certificado confiável." >&2
  exit 1
fi

echo "PASS: HTTPS local com CA e hostname verificados."
echo "ATENÇÃO: Quick Tunnel é temporário e público. Use APENAS dados fictícios."
echo "A API ficará acessível por uma URL HTTPS aleatória exibida abaixo."
echo "Ctrl+C encerra o acesso remoto."
exec cloudflared tunnel --url https://cjbank.com:443 --origin-ca-pool "$CA"
