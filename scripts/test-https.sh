#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
folder=infra/.local-ca
port="${HTTPS_PORT:-8443}"
host="${1:-localhost}"
[[ -s "$folder/ca.crt" && -s "$folder/server.crt" ]] || { echo "Execute scripts/dev-ca.sh"; exit 1; }
openssl verify -CAfile "$folder/ca.crt" "$folder/server.crt"
curl -fsS --cacert "$folder/ca.crt" "https://$host:$port/tls-health" | grep -F 'tls-ok'
for url in / /api/auth/health /api/accounts/health; do
  curl --fail --silent --show-error --cacert "$folder/ca.crt" "https://$host:$port$url" -o /dev/null
done
echo "PASS: HTTPS com CA verificada e APIs acessiveis"
