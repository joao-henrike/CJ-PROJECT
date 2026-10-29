#!/bin/sh
set -eu
if [ -n "${EXPO_TOKEN:-}" ]; then
  exec npm run start:tunnel
fi
exec npm run start:lan
