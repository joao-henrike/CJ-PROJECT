# TLS-edge — terminação HTTPS do CJ-BANK

> Imagem `nginx:1.30.6-alpine3.24-slim`; [nginx.conf](nginx.conf), [overlay HTTPS](../../infra/docker-compose.https.yml), [scripts da CA](../../scripts/dev-ca.sh), [instalador](../../scripts/up-cjbank-local.sh).

## Aplicação real

No laboratório Debian/Kali, Firefox consulta `cjbank.com → 127.0.0.1` via `/etc/hosts`; o container `tls-edge` recebe **TLS em 443**, encaminha por HTTP **interno** para `firewall:8082`, preservando `Host` e fixando `X-Forwarded-Proto: https`. Ele **não** é certificado público nem VPN. HTTP interno não é mTLS.

| Componente | Configuração |
| --- | --- |
| Listener | `listen 443 ssl` |
| Host publish | `HTTPS_BIND_ADDRESS:HTTPS_PORT:443` (após instalador `127.0.0.1:443:443`) |
| Certificado | `infra/.local-ca/server.crt` → `/etc/nginx/tls/server.crt` |
| Chave privada | `infra/.local-ca/server.key` → `/etc/nginx/tls/server.key` |
| Protocolos | TLS 1.2 e 1.3 |
| Cache TLS | `shared:TLS:10m`; timeout 10m |
| Upstream | `http://firewall:8082` via resolver Docker `127.0.0.11` |
| Health | `GET /tls-health` retorna `tls-ok`; Compose `nginx -t` |
| Redes | `client_net` e `edge_net` |
| Recursos/hardening | 1 CPU, 256 MB, read-only FS, tmpfs `/tmp`, `/var/cache/nginx`, `/var/run` |
| Limites | `client_max_body_size 100k`, connect timeout 4s, read timeout 35s |

## Certificado, confiança e renovação

`scripts/dev-ca.sh` gera CA local privada; `scripts/trust-dev-ca.sh` confia a CA no SO/perfis Firefox existentes; `scripts/up-cjbank-local.sh` configura DNS local e reemite o certificado leaf quando precisar de SAN/vencimento. A validade declarada do leaf é 60 dias; **não existe cron de renovação comprovado**. O usuário deve iniciar o script sem `sudo bash` e reiniciar Firefox após confiar na CA.

## Validar sem desativar TLS

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
getent ahostsv4 cjbank.com | head -1
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt \
  -verify_hostname cjbank.com infra/.local-ca/server.crt
curl --noproxy '*' -fsS https://cjbank.com/tls-health
bash scripts/test-cjbank-local.sh
```

`/tls-health` sozinho não demonstra que `frontend` ou APIs funcionam. Não usar `curl -k`, não expor 443 fora do loopback, nunca versionar `.local-ca/ca.key` ou `server.key`.

**Falhas:** `SEC_ERROR_UNKNOWN_ISSUER` → confiar na CA/reiniciar navegador; hostname inválido → revisar SAN e executar instalador; `502` → firewall/gateway; HTTP 500 `/` → frontend/arquivo estático. [Runbook HTTPS](../../docs/runbooks/REDE_HTTPS.md) e [playbook da web](../../docs/playbooks/WEB_INDISPONIVEL.md).
