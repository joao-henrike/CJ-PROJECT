#!/usr/bin/env bash
# Check all running auth replicas without printing environment secrets.
set -euo pipefail
cd "$(dirname "$0")/.."
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml -f infra/docker-compose.pqc.yml "$@"
}
if (( $# > 1 )); then
  echo "Usage: bash scripts/check-email-smtp.sh [authorized-test-email]" >&2
  exit 2
fi
ids="$(dc ps -q auth-service)"
[[ -n "$ids" ]] || { echo "FAIL: auth-service is not running" >&2; exit 1; }
failed=0
sent=0
while IFS= read -r id; do
  echo "===== SMTP | AUTH ${id:0:12} ====="
  if (( $# == 1 && sent == 0 )); then
    sent=1
    sudo docker exec "$id" python -m auth_service.smtp_check --to "$1" || failed=1
  else
    sudo docker exec "$id" python -m auth_service.smtp_check || failed=1
  fi
done <<< "$ids"
exit "$failed"
