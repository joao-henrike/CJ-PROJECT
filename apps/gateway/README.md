# Gateway Nginx — roteamento e balanceamento interno

> Imagem Compose `nginx:1.30.6-alpine3.24-slim`, versão declarada por tag. Código de configuração: [nginx.conf](nginx.conf); Compose: [infra/docker-compose.yml](../../infra/docker-compose.yml).

## Função e caminho

`tls-edge:443` termina HTTPS → `firewall:8082` aplica restrições → `gateway:80` roteia para frontend/APIs. Gateway também possui instância `gateway-standby` com **mesma** configuração, mas o failover é **manual** (porta 8090 só no modo base HTTP, não publicada com HTTPS).

O Nginx resolve DNS Docker via `resolver 127.0.0.11 valid=10s ipv6=off`. Variáveis `$frontend_upstream`, `$auth_upstream`, `$accounts_upstream`, `$payments_upstream` são passadas ao `proxy_pass`. Isso permite reconsulta DNS das réplicas, mas **não garante balanceamento perfeito nem remove necessidade de testes de falha de instância**.

| Entrada externa | Reescrita no gateway | Destino interno |
| --- | --- | --- |
| `/` e telas estáticas | preservada | `http://frontend:3000` |
| `/api/auth/*` | remove `/api/auth/` | `http://auth-service:3000` |
| `/api/accounts/*` | remove `/api/accounts/` | `http://accounts-api:3000` |
| `/api/pix/*` | substitui por `/pix/*` | `http://accounts-api:3000` |
| `/api/payments/*` | remove `/api/payments/` | `http://payments-service:3000` |
| `/gateway-health` | retorno direto | 200 `ok` |
| `/metrics` externo | bloqueado | 404 |
| `/api/*` sem rota definida | bloqueado | 404 |

## Infraestrutura, segurança e logs

- Redes `edge_net` e `bank_net`; porta `80/tcp` **não publicada diretamente no host**.
- Depende de `frontend`, `auth-service`, `accounts-api`, `payments-service` em status healthy.
- Proxy propaga `Host`, `X-Real-IP` vindo da firewall e `X-Forwarded-Proto` já tratado pela borda.
- Logs JSON para stdout, incluindo método, URI sanitizada, status, duração e `upstream_addr`, disponíveis em Docker→Alloy→Loki.
- Hardening do overlay: read-only FS, tmpfs de Nginx, no-new-privileges e limites de recursos.
- Nginx não exporta métricas Prometheus; visibilidade de requisições vem dos backends e logs.

## Diagnóstico

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps gateway gateway-standby frontend auth-service accounts-api payments-service
dc exec -T gateway nginx -t
dc logs --tail=100 gateway gateway-standby
curl --noproxy '*' -I https://cjbank.com/
```

| Sintoma | Investigar |
| --- | --- |
| `502`/DNS fail | Serviços upstream, `bank_net`, logs Nginx, health, resolução Docker |
| Erro só na landing | `frontend` e `index.html`; ver [runbook do frontend](../../docs/playbooks/FRONTEND_HTTP500.md) |
| API 500/422 | Logs do serviço dono; não é sempre erro do Nginx |
| Standby não assume | Não há switch automático; validar configuração e tratamento operacional |
| `nginx -t` falha | Mudança de nginx.conf, mount/config, sintaxe |

Em intervenção, preserve logs/versões e não mexa em volumes. Veja [runbook de borda](../../docs/runbooks/REDE_HTTPS.md) e [playbook de indisponibilidade web](../../docs/playbooks/WEB_INDISPONIVEL.md).
