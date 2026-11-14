#!/usr/bin/env bash
# Automatic trust bootstrap for the CA generated locally by scripts/dev-ca.sh.
# Run as the desktop user (not via sudo), so Firefox/NSS profiles are discovered.
set -euo pipefail
cd "$(dirname "$0")/.."

if (( EUID == 0 )); then
  echo "ERRO: execute 'bash scripts/up-https.sh' sem sudo; o script usara sudo apenas para o trust store do sistema." >&2
  exit 1
fi

ca="infra/.local-ca/ca.crt"
ca_key="infra/.local-ca/ca.key"
[[ -s "$ca" && -s "$ca_key" ]] || {
  echo "ERRO: CA local incompleta; execute bash scripts/dev-ca.sh antes." >&2
  exit 1
}
openssl x509 -in "$ca" -noout >/dev/null
openssl verify -CAfile "$ca" "$ca" >/dev/null
openssl x509 -in "$ca" -noout -text | grep -q 'CA:TRUE' || {
  echo "ERRO: arquivo de CA nao possui CA:TRUE." >&2
  exit 1
}

if ! command -v certutil >/dev/null 2>&1; then
  if command -v apt-get >/dev/null 2>&1; then
    echo "Instalando libnss3-tools para confiar no certificado pelo Firefox..."
    sudo apt-get update -qq
    sudo apt-get install -y libnss3-tools
  else
    echo "ERRO: certutil nao encontrado. Instale a ferramenta NSS da sua distribuicao." >&2
    exit 1
  fi
fi

# Trust the locally generated CA in the OS so curl/Chromium also work without -k.
system_cert="/usr/local/share/ca-certificates/cj-project-local-development.crt"
if command -v update-ca-certificates >/dev/null 2>&1; then
  if [[ ! -f "$system_cert" ]] || ! cmp -s "$ca" "$system_cert"; then
    echo "Confiando na CA LOCAL do CJ-PROJECT no sistema (requer sudo)..."
    sudo install -m 0644 "$ca" "$system_cert"
  fi
  # Rebuild trust even when the source file is unchanged: a previous run might
  # have copied the CA without updating the machine's certificate bundle.
  sudo update-ca-certificates
  if [[ -f /etc/ssl/certs/ca-certificates.crt ]] && \
      ! openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt infra/.local-ca/server.crt >/dev/null 2>&1; then
    echo "ERRO: certificado HTTPS nao e confiavel pelo bundle de CA do Debian." >&2
    echo "Verifique a correspondencia entre ca.crt e server.crt." >&2
    exit 1
  fi
else
  echo "AVISO: nao foi encontrado update-ca-certificates; apenas perfis Firefox/NSS serao preparados." >&2
fi

# Firefox typically uses a separate NSS certificate store, even when the OS
# already trusts the CA. Import the public certificate into existing profiles.
nickname="CJ-PROJECT Local Development CA"
fingerprint="$(openssl x509 -in "$ca" -noout -fingerprint -sha256)"
count=0
declare -A seen=()
for root in \
  "$HOME/.mozilla/firefox" \
  "$HOME/snap/firefox/common/.mozilla/firefox" \
  "$HOME/.var/app/org.mozilla.firefox/.mozilla/firefox"; do
  [[ -d "$root" ]] || continue
  for db in "$root"/*/cert9.db; do
    [[ -f "$db" ]] || continue
    profile="${db%/cert9.db}"
    [[ -z "${seen[$profile]:-}" ]] || continue
    seen[$profile]=1
    (( count += 1 ))
    prior="$(certutil -L -d "sql:$profile" -n "$nickname" -a 2>/dev/null \
      | openssl x509 -noout -fingerprint -sha256 2>/dev/null || true)"
    if [[ "$prior" == "$fingerprint" ]]; then
      certutil -M -d "sql:$profile" -n "$nickname" -t "C,,"
    else
      if certutil -L -d "sql:$profile" -n "$nickname" >/dev/null 2>&1; then
        certutil -D -d "sql:$profile" -n "$nickname"
      fi
      certutil -A -d "sql:$profile" -n "$nickname" -t "C,," -i "$ca"
    fi
    echo "Firefox/NSS preparado: $profile"
  done
done

if (( count == 0 )); then
  echo "AVISO: nenhum perfil Firefox com cert9.db foi encontrado." >&2
  echo "Abra o Firefox uma vez e execute novamente bash scripts/up-https.sh." >&2
else
  echo "CA local instalada em $count perfil(is) Firefox/NSS. Reinicie o navegador se estiver aberto."
fi

echo "PASS: trust local configurado; a chave privada da CA permanece apenas no host."
