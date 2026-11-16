#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ ! -f infra/.env ]]; then
  echo "ERRO: crie infra/.env a partir de infra/.env.example antes de iniciar." >&2
  exit 1
fi

if (( EUID == 0 )); then
  echo "ERRO: execute 'bash scripts/up-https.sh' sem sudo para configurar a confianca do Firefox do usuario correto." >&2
  exit 1
fi

# Keep the existing CA and private key; generate only for a fresh installation.
# When using the app over LAN, optionally set HTTPS_CERT_IP to the real LAN IP.
if [[ ! -s infra/.local-ca/server.crt || ! -s infra/.local-ca/server.key ]]; then
  bash scripts/dev-ca.sh "${HTTPS_CERT_IP:-}"
fi

# Configure trust on the host (Debian system and existing Firefox profiles).
# Docker alone cannot install CA trust into a browser running on the host.
bash scripts/trust-dev-ca.sh

docker compose version >/dev/null
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml -f infra/docker-compose.security.yml config --quiet
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml -f infra/docker-compose.security.yml up -d --build

# Apply an additive email-OTP migration to existing MariaDB volumes.
# Does not delete data and is safe to run repeatedly.
bash scripts/migrate-email-signup.sh

# The local custom-domain bootstrap may renew the leaf without changing the
# Compose config. Force the TLS edge to reload the new certificate in that case.
if [[ "${HTTPS_RECREATE_TLS_EDGE:-0}" == "1" ]]; then
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml up -d --no-deps --force-recreate tls-edge
fi

# Validate TLS and real HTTP routing without disabling certificate validation.
https_port="$(sed -n 's/^HTTPS_PORT=//p' infra/.env | tail -n 1)"
https_port="${https_port:-8443}"
# First test service readiness using the project CA explicitly. This distinguishes a
# TLS connection failure from a browser/system trust-store configuration problem.
ready=0
for attempt in {1..15}; do
  if curl --noproxy '*' --fail --silent --max-time 3 \
      --cacert infra/.local-ca/ca.crt \
      "https://localhost:${https_port}/tls-health" | grep -Fxq 'tls-ok'; then
    ready=1
    break
  fi
  sleep 1
done
if (( ready != 1 )); then
  echo "ERRO: HTTPS da borda nao respondeu, mesmo com a CA local explicita." >&2
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml logs --tail=60 tls-edge firewall >&2 || true
  exit 1
fi

# Then test the OS trust store without --cacert or -k, as a normal browser would.
if ! trust_result="$(curl --noproxy '*' --fail --silent --show-error --max-time 10 \
    "https://localhost:${https_port}/tls-health" 2>&1)"; then
  echo "ERRO: TLS-edge esta funcionando, mas a confianca HTTPS do host falhou:" >&2
  echo "$trust_result" >&2
  echo "Verifique CA do Debian e variaveis CURL_CA_BUNDLE/SSL_CERT_FILE." >&2
  exit 1
fi
if [[ "$trust_result" != "tls-ok" ]]; then
  echo "ERRO: resposta inesperada do TLS-edge: $trust_result" >&2
  exit 1
fi

for route in / /login.html /api/auth/health /api/accounts/health /api/payments/health; do
  curl --noproxy '*' --fail --silent --show-error --max-time 10 \
    "https://localhost:${https_port}${route}" >/dev/null
done
echo "PASS: frontend e APIs disponiveis via HTTPS confiavel no host em https://localhost:${https_port}"
echo "Se o Firefox ja estava aberto, reinicie-o para atualizar o banco de certificados."
