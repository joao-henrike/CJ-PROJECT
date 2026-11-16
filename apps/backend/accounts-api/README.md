# Accounts API — documentação técnica e operacional

> **Fonte de verdade:** [Dockerfile](Dockerfile), [requirements.txt](requirements.txt), código [`accounts_api`](./accounts_api/), [Compose base](../../../infra/docker-compose.yml), [contratos/rotas](../../../docs/API_FLUXOS_DADOS_MAIN.md). As versões abaixo são **pins declarados**, não teste de runtime no computador.

## 1. Função e fluxo no CJ-PROJECT

**Responsabilidade:** Conta, saldo, ledger, transferências, Pix fictício, cartões virtuais, MFA, agendamentos e console gerencial RBAC. A requisição externa chega via `https://cjbank.com` → TLS-edge → firewall Nginx → gateway Nginx → este serviço na porta `3000/tcp` (não publicada no host).

- Prefixos externos atendidos pelo gateway: `/api/accounts/ (e /api/pix/ para /pix/)`.
- Persistência direta: **sim, via MariaDB e asyncmy**.
- Tokens: valida JWT e aplica autorização transacional.
- Dados principais: accounts, transactions, pix_keys, payment_cards, account_preferences, account_security_settings, scheduled_transfers, staff_roles, admin_stepups, admin_cases, admin_audit_events.
- Réplicas base declaradas no Compose: **2**, com `deploy.replicas: 2` e health `/health`. O status healthy testa disponibilidade básica, não operações bancárias end-to-end.
- Métricas `/metrics`: biblioteca comum `aurora_common` e `prometheus-client`; scrape via Prometheus `accounts-api`. Não expor a rota de métricas pela borda pública.
- A imagem se baseia em `python:3.12-slim`, usa app Python com FastAPI/Uvicorn e logging estruturado Docker → Alloy → Loki.

## 2. Versões de dependências (requirements diretas)

| Pacote | Versão exata declarada |
| --- | --- |
| `fastapi` | `0.162.0` |
| `starlette` | `1.10.0` |
| `uvicorn` | `0.54.0` |
| `pydantic` | `2.14.2` |
| `pydantic-settings` | `2.16.2` |
| `asyncmy` | `0.2.17` |
| `PyJWT` | `2.15.1` |
| `prometheus-client` | `0.26.0` |
| `cryptography` | `50.0.2` |
| `httpx` | `0.28.1` |

O requirements de desenvolvimento (`requirements-dev.txt`) e o `pyproject.toml` contêm ferramentas de testes/lint; dependências Python transitivas e imagem de SO **não estão integralmente fixadas por hash**. Consulte [catálogo de versões](../../../docs/VERSOES_DEPENDENCIAS_MAIN.md).

## 3. Módulos e suas responsabilidades

| Módulo | Aplicação |
| --- | --- |
| [`__init__.py`](./accounts_api/__init__.py) | Inicialização do pacote Python |
| [`__main__.py`](./accounts_api/__main__.py) | Inicialização do servidor Uvicorn |
| [`admin.py`](./accounts_api/admin.py) | RBAC/admin/auditoria |
| [`banking_extras.py`](./accounts_api/banking_extras.py) | MFA TOTP/SMS/sessões/transferências agendadas |
| [`cards.py`](./accounts_api/cards.py) | Emissão, bloqueio e pagamentos com cartões demonstrativos |
| [`domain.py`](./accounts_api/domain.py) | Entidades e invariantes de negócio |
| [`main.py`](./accounts_api/main.py) | Entrypoint/montagem de FastAPI, lifespan e dependências |
| [`metrics.py`](./accounts_api/metrics.py) | Métricas Prometheus do serviço |
| [`models.py`](./accounts_api/models.py) | Modelos de dados |
| [`params.py`](./accounts_api/params.py) | Parse de query params |
| [`payloads.py`](./accounts_api/payloads.py) | Validação/parsing de requisição |
| [`pix.py`](./accounts_api/pix.py) | Chaves Pix e ledger simulado |
| [`ports.py`](./accounts_api/ports.py) | Interfaces/protocolos entre camadas |
| [`presenters.py`](./accounts_api/presenters.py) | Conversão da resposta para JSON |
| [`repositories.py`](./accounts_api/repositories.py) | Consultas e persistência MariaDB |
| [`routes.py`](./accounts_api/routes.py) | Roteador de endpoints (contratos HTTP) |
| [`services.py`](./accounts_api/services.py) | Regras de negócio e autorização |
| [`settings.py`](./accounts_api/settings.py) | Pydantic Settings e variáveis de ambiente |

Foram identificados 20 arquivos auxiliares de testes/qualidade nesse pacote. Testes reais ficam em `tests/unit` e `tests/integration`, quando presentes; o banco de testes deve ser **isolado** da stack persistente.

## 4. Rotas declaradas no router principal

| Método HTTP | Path **interno** do serviço |
| --- | --- |
| `GET` | `/health` |
| `GET` | `/balance/me` |
| `GET` | `/me` |
| `GET` | `/transactions` |
| `GET` | `/lookup/{identifier}` |
| `GET` | `/transactions/{id}` |
| `POST` | `/transfers` |
| `GET` | `/pix/keys` |
| `POST` | `/pix/keys` |
| `DELETE` | `/pix/keys/{key_id}` |
| `POST` | `/pix/transfers` |
| `GET` | `/cards` |
| `POST` | `/cards` |
| `POST` | `/cards/{card_id}/status` |
| `POST` | `/cards/payments` |

O prefixo público **não deve ser concatenado cegamente** ao path interno: o Nginx remove/reescreve `/api/accounts/`, e a API de contas também recebe `/api/pix/`. Algumas rotas adicionais estão em `admin.py` e módulos de extensão; para a relação exaustiva consulte [API e fluxo dos dados](../../../docs/API_FLUXOS_DADOS_MAIN.md).

## 5. Ambiente, banco e segurança

- Variáveis encaminhadas pelo Compose e/ou lidas no código: PORT, JWT_SECRET, DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, MARIADB_DATABASE, BILLERS_ACCOUNT_NUMBER; MFA_ENCRYPTION_KEY e SMS_PROVIDER_* são lidas no código, mas não propagadas no Compose base.
- **Nunca** cole `infra/.env`, bearer JWT, credenciais SQL, senhas, TOTP e dados de clientes nos tickets ou logs compartilhados.
- Headers relevantes: `Authorization: Bearer`, `Idempotency-Key`, `X-Transaction-TOTP` quando o fluxo correspondente exigir.
- Conexões são internas ao Docker; alterações de esquema dependem de migração com backup e validação porque o init MariaDB só é automático no volume vazio.
- Operações Pix/cartão/pagamento são de **demonstração**, sem integração real com SPI/DICT, adquirente ou liquidação bancária.

## 6. Saúde, diagnóstico e testes

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps accounts-api
dc logs --tail=100 accounts-api
curl --noproxy '*' -fsS https://cjbank.com/api/accounts/health
```

Para testes Python e integração, consulte [`apps/backend/README.md`](../README.md), [CI](../../../docs/CI_TESTES_OPERACAO_MAIN.md) e o Compose de testes `infra/docker-compose.test.yml`. **Não execute suites que escrevem transações no banco real do laboratório sem revisão prévia**.

## 7. Falhas frequentes e atuação

- HTTP 500/502: correlacione `dc ps`, logs, health/DB DNS e conectividade com upstream. Não reinicie MariaDB antes de salvar evidências.
- 401/403: verifique tipo de token, sessão e autorização/roles, sem imprimir tokens.
- 422: payload inválido ou regra de domínio; não trate como queda do serviço.
- 429: firewall rate limit; examine impacto e tráfego sintético antes de alterar limites.
- Alterações em `requirements.txt`: rebuild/testes controlados; atualizar documentação de pins e CVEs.
- **Worker:** transferência agendada é iniciada em cada réplica pelo lifespan; validar bloqueios SQL e idempotência antes de escalar.

Consulte os [playbooks de incidentes](../../../docs/playbooks/README.md) e o [runbook de operações](../../../docs/runbooks/OPERACAO_DIARIA.md).