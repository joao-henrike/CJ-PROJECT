#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
folder=infra/.local-ca
mkdir -p "$folder"
ip="${1:-}"
if [[ -n "$ip" ]]; then
  if ! [[ "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
    echo "IP LAN invalido (ex.: bash scripts/dev-ca.sh 192.168.1.50)" >&2; exit 2
  fi
  IFS='.' read -r a b c d <<< "$ip"
  for n in "$a" "$b" "$c" "$d"; do
    if (( 10#$n > 255 )); then echo "IPv4 invalido" >&2; exit 2; fi
  done
fi
if [[ -e "$folder/ca.key" && ! -e "$folder/ca.crt" ]] || [[ ! -e "$folder/ca.key" && -e "$folder/ca.crt" ]]; then
  echo "CA incompleta; restaure backup, nao sobrescreva" >&2; exit 1
fi
if [[ ! -e "$folder/ca.crt" ]]; then
  openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 3650 \
    -subj '/CN=CJ-PROJECT Local Development CA' \
    -addext 'basicConstraints=critical,CA:TRUE' \
    -addext 'keyUsage=critical,keyCertSign,cRLSign' \
    -keyout "$folder/ca.key" -out "$folder/ca.crt"
fi
openssl x509 -in "$folder/ca.crt" -noout >/dev/null
openssl pkey -in "$folder/ca.key" -noout >/dev/null
# Optionally add a locally resolved hostname (e.g. cjbank.com) to the leaf.
# This never registers a public domain and does not affect CA trust.
dns="${HTTPS_CERT_DNS:-}"
if [[ -n "$dns" ]]; then
  if [[ ! "$dns" =~ ^[a-z0-9][a-z0-9.-]*[a-z0-9]$ || "$dns" != *.* || "$dns" == *..* || ${#dns} -gt 253 ]]; then
    echo "DNS invalido em HTTPS_CERT_DNS: $dns" >&2
    exit 2
  fi
fi
SAN='DNS:localhost,IP:127.0.0.1'
if [[ -n "$ip" && "$ip" != '127.0.0.1' ]]; then SAN="$SAN,IP:$ip"; fi
if [[ -n "$dns" ]]; then SAN="$SAN,DNS:$dns"; fi
cat > "$folder/leaf.ext" <<EOF
[server]
subjectAltName=$SAN
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
EOF
openssl req -new -newkey rsa:2048 -nodes -subj '/CN=localhost' \
  -keyout "$folder/server.key" -out "$folder/server.csr"
openssl x509 -req -in "$folder/server.csr" \
  -CA "$folder/ca.crt" -CAkey "$folder/ca.key" -CAcreateserial \
  -out "$folder/server.crt" -days 60 -sha256 -extfile "$folder/leaf.ext" -extensions server
openssl verify -CAfile "$folder/ca.crt" "$folder/server.crt"
openssl x509 -in "$folder/server.crt" -noout -checkip 127.0.0.1
if [[ -n "$ip" ]]; then openssl x509 -in "$folder/server.crt" -noout -checkip "$ip"; fi
if [[ -n "$dns" ]]; then
  openssl verify -CAfile "$folder/ca.crt" -verify_hostname "$dns" "$folder/server.crt"
fi
chmod 600 "$folder/ca.key" "$folder/server.key"
chmod 644 "$folder/ca.crt" "$folder/server.crt"
echo "CA PUBLICA (instalar so em ambiente dev): $folder/ca.crt"
echo "Certificado HTTPS: $folder/server.crt; chave privada TLS: $folder/server.key"
echo "NUNCA divulgue $folder/ca.key. Leaf valido por 60 dias."
