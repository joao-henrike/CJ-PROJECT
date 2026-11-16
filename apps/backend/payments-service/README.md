# Payments Service — documentação técnica e operacional

> **Fonte de verdade:** [Dockerfile](Dockerfile), [requirements.txt](requirements.txt), código [`payments_service`](./payments_service/), [Compose base](../../../infra/docker-compose.yml), [contratos/rotas](../../../docs/API_FLUXOS_DADOS_MAIN.md). As versões abaixo são **pins declarados**, não teste de runtime no computador.

## 1. Função e fluxo no CJ-PROJECT

**Responsabilidade:** Fachada HTTP de pagamentos fictícios; chama accounts-api e preserva headers de idempotência e MFA. A requisição externa chega via `https://cjbank.com` → TLS-edge → firewall Nginx → gateway Nginx → este serviço na porta `3000/tcp` (não publicada no host).

- Prefixos externos atendidos pelo gateway: `/api/payments/`.
- Persistência direta: **não; usa HTTP para accounts-api**.
- Tokens: repassa Authorization para accounts-api, que valida.
- Dados principais: não mantém ledger próprio: lançamento final no accounts-api/MariaDB.
- Réplicas base declaradas no Compose: **2**, com `deploy.replicas: 2` e health `/health`. O status healthy testa disponibilidade básica, não operações bancárias end-to-end.
- Métricas `/metrics`: biblioteca comum `aurora_common` e `prometheus-client`; scrape via Prometheus `payments-service`. Não expor a rota de métricas pela borda pública.
- A imagem se baseia em `python:3.12-slim`, usa app Python com FastAPI/Uvicorn e logging estruturado Docker → Alloy → Loki.

## 2. Versões de dependências (requirements diretas)

| Pacote | Versão exata declarada |
| --- | --- |
| `fastapi` | `0.162.0` |
| `starlette` | `1.10.0` |
| `uvicorn` | `0.54.0` |
| `pydantic` | `2.14.2` |
| `pydantic-settings` | `2.16.2` |
| `httpx` | `0.28.1` |
| `prometheus-client` | `0.26.0` |

O requirements de desenvolvimento (`requirements-dev.txt`) e o `pyproject.toml` contêm ferramentas de testes/lint; dependências Python transitivas e imagem de SO **não estão integralmente fixadas por hash**. Consulte [catálogo de versões](../../../docs/VERSOES_DEPENDENCIAS_MAIN.md).

## 3. Módulos e suas responsabilidades

| Módulo | Aplicação |
| --- | --- |
| [`__init__.py`](./payments_service/__init__.py) | Inicialização do pacote Python |
| [`__main__.py`](./payments_service/__main__.py) | Inicialização do servidor Uvicorn |
| [`accounts_client.py`](./payments_service/accounts_client.py) | Cliente httpx do accounts-api |
| [`main.py`](./payments_service/main.py) | Entrypoint/montagem de FastAPI, lifespan e dependências |
| [`metrics.py`](./payments_service/metrics.py) | Métricas Prometheus do serviço |
| [`payloads.py`](./payments_service/payloads.py) | Validação/parsing de requisição |
| [`ports.py`](./payments_service/ports.py) | Interfaces/protocolos entre camadas |
| [`routes.py`](./payments_service/routes.py) | Roteador de endpoints (contratos HTTP) |
| [`services.py`](./payments_service/services.py) | Regras de negócio e autorização |
| [`settings.py`](./payments_service/settings.py) | Pydantic Settings e variáveis de ambiente |

Foram identificados 8 arquivos auxiliares de testes/qualidade nesse pacote. Testes reais ficam em `tests/unit` e `tests/integration`, quando presentes; o banco de testes deve ser **isolado** da stack persistente.

## 4. Rotas declaradas no router principal

| Método HTTP | Path **interno** do serviço |
| --- | --- |
| `GET` | `/health` |
| `POST` | `/create` |

O prefixo público **não deve ser concatenado cegamente** ao path interno: o Nginx remove/reescreve `/api/payments/`, e a API de contas também recebe `/api/pix/`. Algumas rotas adicionais estão em `admin.py` e módulos de extensão; para a relação exaustiva consulte [API e fluxo dos dados](../../../docs/API_FLUXOS_DADOS_MAIN.md).

## 5. Ambiente, banco e segurança

- Variáveis encaminhadas pelo Compose e/ou lidas no código: PORT, ACCOUNTS_API_URL=http://accounts-api:3000, ACCOUNTS_API_TIMEOUT_SECONDS (default em settings), BILLERS_ACCOUNT_NUMBER.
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
dc ps payments-service
dc logs --tail=100 payments-service
curl --noproxy '*' -fsS https://cjbank.com/api/payments/health
```

Para testes Python e integração, consulte [`apps/backend/README.md`](../README.md), [CI](../../../docs/CI_TESTES_OPERACAO_MAIN.md) e o Compose de testes `infra/docker-compose.test.yml`. **Não execute suites que escrevem transações no banco real do laboratório sem revisão prévia**.

## 7. Falhas frequentes e atuação

- HTTP 500/502: correlacione `dc ps`, logs, health/DB DNS e conectividade com upstream. Não reinicie MariaDB antes de salvar evidências.
- 401/403: verifique tipo de token, sessão e autorização/roles, sem imprimir tokens.
- 422: payload inválido ou regra de domínio; não trate como queda do serviço.
- 429: firewall rate limit; examine impacto e tráfego sintético antes de alterar limites.
- Alterações em `requirements.txt`: rebuild/testes controlados; atualizar documentação de pins e CVEs.
- **Semântica:** respeitar idempotência, timeout HTTP e contrato de autenticação antes de retentar operações.

Consulte os [playbooks de incidentes](../../../docs/playbooks/README.md) e o [runbook de operações](../../../docs/runbooks/OPERACAO_DIARIA.md).