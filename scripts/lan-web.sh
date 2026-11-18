#!/usr/bin/env bash
# Explicitly enable the original portal on an authorized isolated lab network.
set -euo pipefail
cd "$(dirname "$0")/.."
if (( EUID == 0 )); then
  echo "Execute como usuario normal; sudo e chamado apenas para Docker." >&2
  exit 2
fi
state="infra/.local-ca/lan-access.env"
domain="cjbank.com"
action="${1:-status}"
if [[ ! -f infra/.env ]]; then
  echo "Prepare a instalacao local primeiro." >&2
  exit 1
fi
dc() {
  sudo env CJ_LAN_IP="$ip" CJ_LAN_CIDR="$cidr" docker compose \
    --env-file infra/.env --profile https --profile lan \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml -f infra/docker-compose.lan.yml "$@"
}
case "$action" in
  start)
    if [[ $# != 2 ]]; then
      echo "Uso: bash scripts/lan-web.sh start IP_PRIVADO_DO_SERVIDOR" >&2
      ip -4 -br addr
      exit 2
    fi
    if [[ -e "$state" ]]; then
      read -r old_ip old_cidr < "$state"
      if [[ "$old_ip" != "$2" ]]; then
        echo "Pare o modo LAN anterior antes de alterar o IP." >&2
        exit 2
      fi
    fi
    test -s infra/.local-ca/ca.crt && test -s infra/.local-ca/server.crt && test -s infra/.local-ca/server.key || {
      echo "Execute primeiro bash scripts/up-cjbank-local.sh." >&2
      exit 1
    }
    openssl verify -CAfile infra/.local-ca/ca.crt -verify_hostname "$domain" infra/.local-ca/server.crt
    curl --noproxy '*' --fail --silent --show-error --max-time 8 \
      --resolve "$domain:443:127.0.0.1" --cacert infra/.local-ca/ca.crt \
      "https://$domain/tls-health" | grep -Fxq tls-ok || {
        echo "HTTPS loopback indisponivel; execute o start local primeiro." >&2
        exit 1
    }
    result="$(python3 scripts/prepare-lan.py "$2")"
    read -r ip cidr <<< "$result"
    umask 077
    printf '%s %s\n' "$ip" "$cidr" > "$state"
    dc config --quiet
    if ! dc up -d --build --no-deps --wait --wait-timeout 90 lan-edge lan-dns; then
      dc ps -a
      dc logs --tail 80 lan-edge lan-dns >&2 || true
      dc stop lan-edge lan-dns || true
      exit 1
    fi
    if ! curl --noproxy '*' --fail --silent --show-error --max-time 8 \
      --resolve "$domain:443:$ip" --cacert infra/.local-ca/ca.crt \
      "https://$domain/tls-health" | grep -Fxq tls-ok; then
      echo "Nao foi possivel comprovar HTTPS no IP LAN pelo host. Revise ACL e binding; nao amplie permissoes." >&2
      dc logs --tail 40 lan-edge lan-dns >&2 || true
      dc stop lan-edge lan-dns || true
      exit 1
    fi
    echo "HTTPS LAN validado pelo host: https://$domain -> $ip"
    echo "DNS dedicado: $ip (somente alias do laboratorio, nao DNS recursivo)"
    echo "Configure somente dispositivos de teste autorizados; CA publica: infra/.local-ca/ca.crt"
    echo "Valide em outro dispositivo da rede; nao encaminhe portas no roteador."
    ;;
  stop|status|logs)
    if [[ ! -s "$state" ]]; then
      echo "Nenhum IP de LAN registrado."
      exit 0
    fi
    read -r ip cidr < "$state"
    case "$action" in
      stop) dc stop lan-edge lan-dns; rm -f "$state" ;;
      status) dc ps -a lan-edge lan-dns ;;
      logs) dc logs --tail 100 lan-edge lan-dns ;;
    esac
    ;;
  *) echo "Uso: bash scripts/lan-web.sh {start IP|stop|status|logs}" >&2; exit 2 ;;
esac
