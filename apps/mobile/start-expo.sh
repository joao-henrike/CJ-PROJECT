#!/bin/sh
set -eu
if [ "${CJ_MOBILE_TUNNEL:-0}" = "1" ] || [ -n "${EXPO_TOKEN:-}" ]; then
  exec npm run start:tunnel
fi
exec npm run start:lan
