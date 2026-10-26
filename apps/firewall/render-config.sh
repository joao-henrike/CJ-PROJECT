#!/bin/sh
set -eu
: "${DNS_RESOLVER:=127.0.0.11}"
: "${GATEWAY_HOST:=gateway}"
: "${GATEWAY_STANDBY_HOST:=gateway-standby}"
: "${TRUSTED_PROXY_CIDR:=172.30.10.10/32}"
export DNS_RESOLVER GATEWAY_HOST GATEWAY_STANDBY_HOST TRUSTED_PROXY_CIDR
envsubst '${DNS_RESOLVER} ${GATEWAY_HOST} ${GATEWAY_STANDBY_HOST} ${TRUSTED_PROXY_CIDR}' < /etc/nginx/nginx.conf.template > /etc/nginx/nginx.conf
if [ "$#" -gt 0 ]; then exec "$@"; fi
exec nginx -g 'daemon off;'
