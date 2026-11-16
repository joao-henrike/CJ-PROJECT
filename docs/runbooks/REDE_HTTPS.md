# Runbook — DNS local, TLS, firewall e Nginx

**Objetivo:** instalar, validar e manter `https://cjbank.com` **apenas no host Kali/Debian**. **Não** é uma configuração pública.

## Topologia

`/etc/hosts cjbank.com → 127.0.0.1` → `tls-edge:443` → `firewall:8082` → `gateway:80` → front/APIs. No overlay HTTPS, portas HTTP de host 8080/8090 são removidas por `!override []`. DNS interno Docker 127.0.0.11, redes `edge_net`, `client_net` e `bank_net`.

## Primeira instalação

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || { echo "ERRO: configure infra/.env"; exit 1; }
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc config --quiet
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh
```

Este script **não gera `infra/.env`**: copie integralmente `infra/.env.example` e configure os nove segredos no [guia de instalação](../INSTALL_HTTPS_NEW_PC.md) antes. Executar como usuário normal; scripts podem pedir sudo somente para confiança no host/Docker.

## Verificações separadas por camada

```bash
getent ahostsv4 cjbank.com | head -1
sudo ss -ltnp | grep ':443 '
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt \
  -verify_hostname cjbank.com infra/.local-ca/server.crt
curl --noproxy '*' -fsS https://cjbank.com/tls-health
curl --noproxy '*' -fsS -o /dev/null -w 'Landing: %{http_code}\n' https://cjbank.com/
dc exec -T tls-edge nginx -t
dc exec -T firewall nginx -t
dc exec -T gateway nginx -t
dc logs --tail=75 tls-edge firewall gateway
```

**Interpretação:** TLS 200 + landing 500 indica falha após a borda, investigue frontend (como `EACCES`). 502 implica upstream DNS/porta/serviço. Health 200 do Nginx **não** garante aplicação funcional.

## Renovação, problemas e segurança

- CA privada em `infra/.local-ca`; servidor SAN `cjbank.com`; leaf válido 60 dias. O script principal verifica SAN e proximidade do vencimento ao rodar; **sem cron comprovado**.
- Firefox `SEC_ERROR_UNKNOWN_ISSUER`: confiar CA via `scripts/trust-dev-ca.sh`, reiniciar navegador, nunca `curl -k`.
- Domínio aponta para IP público: revisar `/etc/hosts` no **mesmo host**; não usar DNS externo para este endereço.
- Porta 443 em uso: identificar dono via `sudo ss -ltnp`; não matar serviços de outras instalações sem avaliação.
- Alterou `nginx.conf`: testar `nginx -t` e planejar `reload`/recreate apenas do proxy.
- Evitar logs com dados pessoais, nunca divulgar `ca.key`, `server.key`, `.env`; não abrir 443/3001/9090/3100 à Internet.

Mais: [TLS-edge](../../apps/tls-edge/README.md), [firewall](../../apps/firewall/README.md), [gateway](../../apps/gateway/README.md), [playbook web indisponível](../playbooks/WEB_INDISPONIVEL.md).
