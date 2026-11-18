#!/usr/bin/env bash
# Control only the isolated public showcase. No banking-stack teardown.
set -euo pipefail
cd "$(dirname "$0")/.."
project="${CJ_PUBLIC_PROJECT:-cj-project-public}"
[[ "$project" =~ ^[a-z0-9][a-z0-9_-]*-public$ ]] || {
  echo "CJ_PUBLIC_PROJECT must be a separate name ending in -public." >&2
  exit 2
}
dc() {
  docker compose --env-file /dev/null -p "$project" \
    -f infra/docker-compose.public.yml --profile public "$@"
}
get_url() {
  local cid started url
  cid="$(dc ps -q cloudflared)"
  [[ -n "$cid" ]] || return 1
  [[ "$(docker inspect -f '{{.State.Running}}' "$cid")" == true ]] || return 1
  started="$(docker inspect -f '{{.State.StartedAt}}' "$cid")"
  url="$(docker logs --since "$started" "$cid" 2>&1 \
    | grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -n 1 || true)"
  [[ -n "$url" ]] || return 1
  printf '%s\n' "$url"
}
case "${1:-status}" in
  start)
    dc config --quiet
    dc up -d public-showcase cloudflared
    for ((i=0; i<60; i++)); do
      if url="$(get_url)"; then
        printf 'URL HTTPS temporaria (valide em outra rede): %s\n' "$url"
        exit 0
      fi
      sleep 2
    done
    echo "URL ainda nao confirmada; consulte logs/status. Containers nao foram removidos." >&2
    dc ps
    exit 1
    ;;
  stop)
    dc stop cloudflared public-showcase
    ;;
  status)
    dc ps
    get_url || echo "Nenhum endereco confirmado no processo atual."
    ;;
  url)
    get_url || { echo "Nenhum endereco confirmado no processo atual." >&2; exit 1; }
    ;;
  logs)
    dc logs --tail 100 cloudflared public-showcase
    ;;
  check)
    dc config --quiet
    dc run --rm --no-deps public-showcase python -B /app/scripts/serve-public-showcase.py --check
    ;;
  *)
    echo "Uso: bash scripts/public-web.sh {start|stop|status|url|logs|check}" >&2
    exit 2
    ;;
esac
