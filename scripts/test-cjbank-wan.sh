#!/usr/bin/env bash
# Read-only public WAN smoke test for a *staging* CJ BANK endpoint.
# Do not print credentials or send account data.
set -euo pipefail
PUBLIC_BASE="${1:-}"
if [[ -z "$PUBLIC_BASE" ]]; then
  echo "Uso: bash scripts/test-cjbank-wan.sh https://SUA-URL.trycloudflare.com" >&2
  exit 2
fi
python3 - "$PUBLIC_BASE" <<'PY'
import ipaddress
import sys
from urllib.parse import urlsplit
u = urlsplit(sys.argv[1])
if u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ("", "/"):
    raise SystemExit("FAIL: informe apenas uma origem HTTPS pública, sem credenciais, caminho ou query")
try:
    ip = ipaddress.ip_address(u.hostname)
except ValueError:
    if "." not in u.hostname or u.hostname.lower().endswith((".localhost", ".local", ".internal")):
        raise SystemExit("FAIL: hostname local não é um destino WAN")
else:
    if not ip.is_global:
        raise SystemExit("FAIL: endereço IP não é público")
print("PASS: formato da origem HTTPS")
PY
PUBLIC_BASE="${PUBLIC_BASE%/}"
FAILURES=0
request() {
  local name="$1" route="$2" expected="$3" status
  # A single GET per route. No cookies, tokens, writes, redirects, or TLS bypass.
  status="$(curl -sS --connect-timeout 7 --max-time 15 \
    --proto '=https' --output /dev/null --write-out '%{http_code}' \
    "$PUBLIC_BASE$route")" || status="000"
  if [[ "$status" == "$expected" ]]; then
    printf 'PASS %-32s HTTP %s\n' "$name" "$status"
  else
    printf 'FAIL %-32s HTTP %s (esperado %s)\n' "$name" "$status" "$expected"
    FAILURES=$((FAILURES + 1))
  fi
}
echo "===== CJ BANK | WAN STAGING ====="
request "Landing" "/" "200"
request "Login web" "/login.html" "200"
request "TLS edge" "/tls-health" "200"
request "API autenticação" "/api/auth/health" "200"
request "API contas" "/api/accounts/health" "200"
request "API pagamentos" "/api/payments/health" "200"
request "Contas privadas sem JWT" "/api/accounts/me" "401"
request "Métricas privadas" "/metrics" "404"
request "Métricas Auth privadas" "/api/auth/metrics" "404"
if (( FAILURES > 0 )); then
  echo "FAIL: $FAILURES verificações. Nao divulgue o endereco de staging ate corrigir."
  exit 1
fi
echo "PASS: smoke test WAN concluído. Isto NÃO equivale a pentest, teste de carga ou segurança de produção."
