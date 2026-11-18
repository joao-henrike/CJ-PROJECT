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
    if ! dc up -d --build --wait --wait-timeout 90 public-showcase; then
      dc ps -a
      dc logs --tail 80 public-showcase >&2
      cid="$(dc ps -a -q public-showcase)"
      if [[ -n "$cid" ]]; then
        docker inspect -f '{{json .State.Health}}' "$cid" >&2 || true
      fi
      exit 1
    fi
    dc up -d cloudflared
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
    dc build public-showcase
    dc run --rm --no-deps public-showcase python -B /app/scripts/serve-public-showcase.py --check
    # Real service lifecycle smoke without touching running publication.
    smoke_project="cj-showcase-check-$$-public"
    smoke() {
      docker compose --env-file /dev/null -p "$smoke_project" \
        -f infra/docker-compose.public.yml "$@"
    }
    trap 'smoke down >/dev/null 2>&1 || true' EXIT
    if ! smoke up -d --build --wait --wait-timeout 90 public-showcase; then
      smoke ps -a
      smoke logs --tail 100 public-showcase >&2
      exit 1
    fi
    smoke exec -T public-showcase python -B -c 'import urllib.request; r=urllib.request.urlopen("http://127.0.0.1:8080/", timeout=5); assert r.status == 200 and b"fict" in r.read()'
    echo "PASS: real showcase container startup (no public tunnel)"
    ;;
  *)
    echo "Uso: bash scripts/public-web.sh {start|stop|status|url|logs|check}" >&2
    exit 2
    ;;
esac
