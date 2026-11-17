#!/usr/bin/env bash
# Opt-in PQC demo: start existing stack, then enable TLS overlay and prove negotiation.
set -euo pipefail
cd "$(dirname "$0")/.."
(( EUID != 0 )) || { echo "Execute como usuario normal, sem sudo"; exit 1; }
bash scripts/init-pqc.sh
bash scripts/up-cjbank-local.sh
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml -f infra/docker-compose.pqc.yml "$@"
}
dc config --quiet
dc exec -T accounts-api python -m accounts_api.pqc selftest
# Validate the alternative configuration in a disposable container before replacing the edge.
dc run --rm --no-deps tls-edge nginx -t
dc up -d --no-deps --force-recreate tls-edge
if ! bash scripts/test-pqc-tls.sh; then
  echo "FAIL: negociacao hibrida nao comprovada. Para voltar ao TLS base: bash scripts/up-cjbank-local.sh"
  exit 1
fi
bash scripts/test-cjbank-local.sh
echo "PASS: primitivas e transporte hibrido verificados. Teste o endpoint de comprovante autenticar/autorizar separadamente."
