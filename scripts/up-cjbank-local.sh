#!/usr/bin/env bash
# One-command, loopback-only HTTPS for https://cjbank.com on this Debian host.
# This shadows a potentially real public cjbank.com ONLY on this machine.
set -euo pipefail
cd "$(dirname "$0")/.."

domain="cjbank.com"
url="https://$domain"
ca_dir="infra/.local-ca"
ca="$ca_dir/ca.crt"
leaf="$ca_dir/server.crt"

if (( EUID == 0 )); then
  echo "ERRO: execute este comando como usuario normal, sem sudo." >&2
  exit 1
fi
if [[ ! -f infra/.env ]]; then
  echo "ERRO: infra/.env nao encontrado; configure os segredos locais antes de iniciar." >&2
  exit 1
fi
if [[ ! -r /etc/hosts ]]; then
  echo "ERRO: nao foi possivel ler /etc/hosts." >&2
  exit 1
fi

# Do not silently override mappings owned by other tools, corporate policies
# or another local environment.
existing_ips="$(awk -v d="$domain" '
  { sub(/#.*/, ""); for (i = 2; i <= NF; i++) if ($i == d) print $1 }
' /etc/hosts)"
if [[ -n "$existing_ips" ]]; then
  while IFS= read -r ip; do
    if [[ "$ip" != "127.0.0.1" ]]; then
      echo "ERRO: $domain ja possui um mapeamento diferente em /etc/hosts ($ip)." >&2
      echo "Resolva esse conflito antes de executar o script." >&2
      exit 1
    fi
  done <<< "$existing_ips"
else
  echo "Configurando nome LOCAL $domain -> 127.0.0.1 (requer sudo)..."
  printf '\n127.0.0.1 %s # CJ-PROJECT local only\n' "$domain" | sudo tee -a /etc/hosts >/dev/null
fi

# Keep the original passwords/secrets and application data. Change only
# presentation URLs and bind/port, with a one-time private backup.
umask 077
mkdir -p "$ca_dir"
env_backup="$ca_dir/env-before-local-cjbank.bak"
if [[ ! -e "$env_backup" ]]; then
  cp -p infra/.env "$env_backup"
  chmod 600 "$env_backup"
fi
set_env() {
  local key="$1" value="$2"
  if grep -q "^$key=" infra/.env; then
    sed -i "s|^$key=.*|$key=$value|" infra/.env
  else
    printf '%s=%s\n' "$key" "$value" >> infra/.env
  fi
}
set_env HTTPS_BIND_ADDRESS 127.0.0.1
set_env HTTPS_PORT 443
set_env PORTAL_BASE_URL "$url"
set_env GOOGLE_CALLBACK_URL "$url/api/auth/google/callback"

# Preserve the previous optional LAN SAN if the existing leaf had one.
cert_ip="${HTTPS_CERT_IP:-}"
if [[ -z "$cert_ip" && -s "$leaf" ]]; then
  cert_ip="$(openssl x509 -in "$leaf" -noout -ext subjectAltName 2>/dev/null \
    | grep -oE 'IP Address:([0-9]{1,3}\.){3}[0-9]{1,3}' \
    | cut -d: -f2 \
    | grep -vx '127.0.0.1' \
    | head -n 1 || true)"
fi

# Reuse the original CA. Issue a new leaf only if the existing one cannot
# validate the requested hostname or expires within seven days.
renew=1
if [[ -s "$ca" && -s "$leaf" ]] \
  && openssl verify -CAfile "$ca" -verify_hostname "$domain" "$leaf" >/dev/null 2>&1 \
  && openssl x509 -in "$leaf" -noout -checkend 604800 >/dev/null 2>&1; then
  renew=0
fi
if (( renew == 1 )); then
  echo "Emitindo certificado HTTPS local para $domain, mantendo a CA existente..."
  HTTPS_CERT_DNS="$domain" bash scripts/dev-ca.sh "$cert_ip"
fi

# Make sure the locally served name resolves to this host before any request.
resolved="$(getent ahostsv4 "$domain" | awk 'NR == 1 { print $1 }')"
if [[ "$resolved" != "127.0.0.1" ]]; then
  echo "ERRO: $domain resolveu para '$resolved', em vez de 127.0.0.1." >&2
  exit 1
fi

# Docker uses infra/.env (which we changed above); the bind is 127.0.0.1:443.
# Recreate only TLS edge when the server certificate has changed; no volumes
# are removed or reset.
if (( renew == 1 )); then export HTTPS_RECREATE_TLS_EDGE=1; fi
bash scripts/up-https.sh

echo "Validando HTTPS e rotas com o nome local escolhido..."
# Check the CA chain AND DNS SAN, with a nonzero exit code on mismatch.
openssl verify -CAfile "$ca" -verify_hostname "$domain" "$leaf"
# Also check the certificate actually served by Nginx over localhost.
curl --noproxy '*' --fail --silent --show-error --max-time 10 \
  -o /dev/null "$url/tls-health"
for route in / /login.html /api/auth/health /api/accounts/health /api/payments/health; do
  http_code="$(curl --noproxy '*' --fail --silent --show-error --max-time 10 \
    -o /dev/null -w '%{http_code}' "$url$route")"
  echo "$url$route -> HTTP $http_code"
done
echo "PASS: CJ Bank local em $url"
echo "Se o Firefox estava aberto, feche-o completamente e abra novamente."
echo "Aviso: $domain e resolvido localmente; este procedimento NAO registra o dominio publico."
