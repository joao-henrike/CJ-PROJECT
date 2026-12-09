#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
SIEM_DIR="infra/siem"
CERT_DIR="$SIEM_DIR/config/wazuh_indexer_ssl_certs"
ENV_FILE="$SIEM_DIR/.env"
INDEXER_TEMPLATE="$SIEM_DIR/config/wazuh_indexer/internal_users.yml.template"
DASHBOARD_TEMPLATE="$SIEM_DIR/config/wazuh_dashboard/wazuh.yml.template"
command -v docker >/dev/null || { echo "Docker não encontrado." >&2; exit 1; }
command -v openssl >/dev/null || { echo "OpenSSL não encontrado." >&2; exit 1; }
command -v python3 >/dev/null || { echo "Python 3 não encontrado." >&2; exit 1; }
test -s infra/.env || { echo "Crie infra/.env a partir de infra/.env.example antes de continuar." >&2; exit 1; }
mkdir -p "$CERT_DIR"
chmod 700 "$SIEM_DIR" "$CERT_DIR"
if [[ ! -s "$ENV_FILE" && ( -s "$SIEM_DIR/config/wazuh_indexer/internal_users.yml" || -s "$SIEM_DIR/config/wazuh_dashboard/wazuh.yml" || -s "$CERT_DIR/root-ca.pem" ) ]]; then
  echo "Credenciais locais ausentes, mas a configuração/certificados SIEM já existem. Restaure infra/siem/.env do backup; não gere credenciais novas sobre volumes existentes." >&2
  exit 1
fi
if [[ ! -s "$ENV_FILE" ]]; then
  umask 077
  cat > "$ENV_FILE" <<EOF
WAZUH_INDEXER_PASSWORD=$(python3 -c 'import secrets,string; a=string.ascii_letters+string.digits+"_@%+="; p=[secrets.choice(string.ascii_uppercase),secrets.choice(string.ascii_lowercase),secrets.choice(string.digits),secrets.choice("_@%+=")]+[secrets.choice(a) for _ in range(44)]; secrets.SystemRandom().shuffle(p); print("".join(p))')
WAZUH_DASHBOARD_PASSWORD=$(python3 -c 'import secrets,string; a=string.ascii_letters+string.digits+"_@%+="; p=[secrets.choice(string.ascii_uppercase),secrets.choice(string.ascii_lowercase),secrets.choice(string.digits),secrets.choice("_@%+=")]+[secrets.choice(a) for _ in range(44)]; secrets.SystemRandom().shuffle(p); print("".join(p))')
WAZUH_API_PASSWORD=$(python3 -c 'import secrets,string; a=string.ascii_letters+string.digits+"_@%+="; p=[secrets.choice(string.ascii_uppercase),secrets.choice(string.ascii_lowercase),secrets.choice(string.digits),secrets.choice("_@%+=")]+[secrets.choice(a) for _ in range(44)]; secrets.SystemRandom().shuffle(p); print("".join(p))')
WAZUH_GRAFANA_PASSWORD=$(python3 -c 'import secrets,string; a=string.ascii_letters+string.digits+"_@%+="; p=[secrets.choice(string.ascii_uppercase),secrets.choice(string.ascii_lowercase),secrets.choice(string.digits),secrets.choice("_@%+=")]+[secrets.choice(a) for _ in range(44)]; secrets.SystemRandom().shuffle(p); print("".join(p))')
EOF
  chmod 600 "$ENV_FILE"
fi
set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a
hash_password() {
  docker run --rm --entrypoint /bin/bash -e "SIEM_PASSWORD=$1" wazuh/wazuh-indexer:4.14.11 \
    -lc '/usr/share/wazuh-indexer/plugins/opensearch-security/tools/hash.sh -p "$SIEM_PASSWORD" | tail -n 1'
}
if [[ ! -s "$SIEM_DIR/config/wazuh_indexer/internal_users.yml" ]]; then
  ADMIN_HASH="$(hash_password "$WAZUH_INDEXER_PASSWORD")"
  DASHBOARD_HASH="$(hash_password "$WAZUH_DASHBOARD_PASSWORD")"
  GRAFANA_HASH="$(hash_password "$WAZUH_GRAFANA_PASSWORD")"
  python3 - "$INDEXER_TEMPLATE" "$SIEM_DIR/config/wazuh_indexer/internal_users.yml" "$ADMIN_HASH" "$DASHBOARD_HASH" "$GRAFANA_HASH" <<'PY'
from pathlib import Path
import sys
src, dst, admin_hash, dashboard_hash, grafana_hash = sys.argv[1:]
data = Path(src).read_text().replace("__ADMIN_HASH__", admin_hash).replace("__DASHBOARD_HASH__", dashboard_hash).replace("__GRAFANA_HASH__", grafana_hash)
Path(dst).write_text(data)
PY
  chmod 600 "$SIEM_DIR/config/wazuh_indexer/internal_users.yml"
fi
if [[ ! -s "$SIEM_DIR/config/wazuh_dashboard/wazuh.yml" ]]; then
  python3 - "$DASHBOARD_TEMPLATE" "$SIEM_DIR/config/wazuh_dashboard/wazuh.yml" "$WAZUH_API_PASSWORD" <<'PY'
from pathlib import Path
import sys
src, dst, password = sys.argv[1:]
Path(dst).write_text(Path(src).read_text().replace("__WAZUH_API_PASSWORD__", password))
PY
  chmod 600 "$SIEM_DIR/config/wazuh_dashboard/wazuh.yml"
fi
if [[ ! -s "$CERT_DIR/root-ca.pem" ]]; then
  docker compose --env-file infra/.env --env-file "$ENV_FILE" \
    -f infra/docker-compose.yml -f infra/docker-compose.siem.yml \
    --profile siem-setup run --rm wazuh-certs-generator
fi
for cert in root-ca.pem wazuh.indexer.pem wazuh.indexer-key.pem admin.pem admin-key.pem wazuh.manager.pem wazuh.manager-key.pem wazuh.dashboard.pem wazuh.dashboard-key.pem root-ca-manager.pem; do
  test -s "$CERT_DIR/$cert" || { echo "Certificado ausente: $CERT_DIR/$cert" >&2; exit 1; }
done
echo "Bootstrap do SIEM concluído. Segredos locais em $ENV_FILE."
echo "Próximo passo: bash scripts/up-siem.sh"
