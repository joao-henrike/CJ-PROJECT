#!/usr/bin/env bash
# Read-only end-to-end TLS/HTTP validation for the Debian-only cjbank.com setup.
# Does not disable certificate validation or change Docker/CA/hosts settings.
set -euo pipefail
cd "$(dirname "$0")/.."

domain="cjbank.com"
base="https://$domain"
ca="infra/.local-ca/ca.crt"
leaf="infra/.local-ca/server.crt"
os_ca="/etc/ssl/certs/ca-certificates.crt"

fail() { echo "FAIL: $*" >&2; exit 1; }
pass() { echo "PASS: $*"; }

[[ -s "$ca" && -s "$leaf" ]] || fail "CA/certificado inexistente em infra/.local-ca/"
[[ -s "$os_ca" ]] || fail "bundle de CA do sistema inexistente: $os_ca"

# Ensure the hostname is mapped locally: a valid TLS certificate alone does
# not establish that traffic stays on the intended loopback host.
if ! awk -v d="$domain" '
  { sub(/#.*/, ""); if ($1 == "127.0.0.1") {
    for (i = 2; i <= NF; ++i) if ($i == d) ok=1
  }}
  END {exit !ok}
' /etc/hosts; then
  fail "$domain nao esta mapeado para 127.0.0.1 em /etc/hosts"
fi
resolved="$(getent ahostsv4 "$domain" | awk 'NR==1 {print $1}')"
[[ "$resolved" == "127.0.0.1" ]] || fail "$domain resolveu para ${resolved:-vazio}, nao 127.0.0.1"
pass "nome local aponta para 127.0.0.1"

if ! openssl verify -CAfile "$ca" -verify_hostname "$domain" "$leaf"; then
  fail "certificado nao passou na CA do projeto ou no SAN do dominio"
fi
if ! openssl verify -CAfile "$os_ca" -verify_hostname "$domain" "$leaf"; then
  fail "CA do Debian nao confia no certificado do dominio"
fi
pass "cadeia TLS + hostname cjbank.com aceitos pelo Debian"

if ! openssl x509 -in "$leaf" -noout -checkend 604800 >/dev/null; then
  echo "WARN: certificado do servidor vence em 7 dias ou menos; execute bash scripts/up-cjbank-local.sh" >&2
fi

# Checking the actual listener prevents a file on disk from being mistaken
# for the certificate presented by Nginx. curl uses the system CA by default.
health="$(curl --noproxy '*' --fail --silent --show-error --max-time 10 "$base/tls-health")" || fail "TLS-edge nao respondeu com certificado confiavel"
[[ "$health" == "tls-ok" ]] || fail "endpoint /tls-health retornou resposta inesperada: $health"
pass "tls-edge apresenta certificado valido para $domain"

for route in / /login.html /dashboard.html /assets/js/login.js \
  /api/auth/health /api/accounts/health /api/payments/health; do
  code="$(curl --noproxy '*' --fail --silent --show-error --max-time 10 \
    -o /dev/null -w '%{http_code}' "$base$route")" || fail "rota falhou: $route (HTTP ${code:-indisponivel})"
  [[ "$code" == 200 ]] || fail "$route retornou HTTP $code em vez de 200"
  printf 'PASS: %-32s HTTP %s\n' "$route" "$code"
done

echo "PASS: validacao tecnica do HTTPS cjbank.com concluida."
echo "PENDENTE MANUAL: verificar Firefox, login, dashboard, navegacao e MFA com dados ficticios."
