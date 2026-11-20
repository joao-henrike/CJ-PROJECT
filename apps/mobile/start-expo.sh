#!/bin/sh
set -eu
# Expo SDK 58 exige login no --tunnel padrão. No WAN CJ BANK, usamos apenas
# o segundo Cloudflare Quick Tunnel, ligado ao Metro que roda em modo LAN.
if [ "${CJ_MOBILE_CLOUDFLARE:-0}" = "1" ]; then
  : "${EXPO_PACKAGER_PROXY_URL:?Defina a URL HTTPS do túnel Cloudflare Metro}"
  exec npm run start:lan
fi
if [ "${CJ_MOBILE_TUNNEL:-0}" = "1" ] || [ -n "${EXPO_TOKEN:-}" ]; then
  exec npm run start:tunnel
fi
exec npm run start:lan
