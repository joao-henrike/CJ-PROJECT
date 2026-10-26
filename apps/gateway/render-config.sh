#!/bin/sh
set -eu
: "${DNS_RESOLVER:=127.0.0.11}"
: "${FRONTEND_HOST:=frontend}"
: "${AUTH_SERVICE_HOST:=auth-service}"
: "${ACCOUNTS_API_HOST:=accounts-api}"
: "${PAYMENTS_SERVICE_HOST:=payments-service}"
export DNS_RESOLVER FRONTEND_HOST AUTH_SERVICE_HOST ACCOUNTS_API_HOST PAYMENTS_SERVICE_HOST
envsubst '${DNS_RESOLVER} ${FRONTEND_HOST} ${AUTH_SERVICE_HOST} ${ACCOUNTS_API_HOST} ${PAYMENTS_SERVICE_HOST}' < /etc/nginx/nginx.conf.template > /etc/nginx/nginx.conf
if [ "$#" -gt 0 ]; then exec "$@"; fi
exec nginx -g 'daemon off;'
