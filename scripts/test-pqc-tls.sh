#!/usr/bin/env bash
# Force a full handshake offering ONLY the hybrid group and verify CA + hostname.
set -euo pipefail
cd "$(dirname "$0")/.."
test -s infra/.local-ca/ca.crt || { echo "CA local ausente"; exit 1; }
[[ "$(getent ahostsv4 cjbank.com | awk 'NR==1 {print $1}')" == 127.0.0.1 ]] || {
  echo "FAIL: cjbank.com nao aponta para loopback"; exit 1;
}
umask 077
out="$(mktemp)"
trap 'rm -f "$out"' EXIT
if ! printf 'GET /tls-health HTTP/1.1\r\nHost: cjbank.com\r\nConnection: close\r\n\r\n' |
  timeout 20 openssl s_client -connect 127.0.0.1:443 -servername cjbank.com \
    -CAfile infra/.local-ca/ca.crt -verify_hostname cjbank.com -verify_return_error \
    -tls1_3 -groups X25519MLKEM768 -quiet >"$out" 2>&1; then
  echo "FAIL: handshake TLS hibrido nao comprovado; confira OpenSSL cliente/servidor (3.5+), CA e logs."
  exit 1
fi
grep -Eq '^HTTP/1\.[01] 200 ' "$out" && grep -q '^tls-ok' "$out" || {
  echo "FAIL: resposta HTTPS esperada ausente"; exit 1;
}
echo "PASS: TLS 1.3 com oferta exclusiva X25519MLKEM768, CA/hostname e resposta HTTP 200."
echo "Outros clientes podem negociar grupos classicos; isto nao prova PQC universal."
