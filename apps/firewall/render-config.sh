#!/bin/sh
set -eu
: "${DNS_RESOLVER:=127.0.0.11}"
: "${GATEWAY_HOST:=gateway}"
: "${GATEWAY_STANDBY_HOST:=gateway-standby}"
export DNS_RESOLVER GATEWAY_HOST GATEWAY_STANDBY_HOST
envsubst '${DNS_RESOLVER} ${GATEWAY_HOST} ${GATEWAY_STANDBY_HOST}' < /etc/nginx/nginx.conf.template > /etc/nginx/nginx.conf
if [ "$#" -gt 0 ]; then exec "$@"; fi
exec nginx -g 'daemon off;'
