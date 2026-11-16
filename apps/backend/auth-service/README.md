# Auth Service — documentação técnica e operacional

> **Fonte de verdade:** [Dockerfile](Dockerfile), [requirements.txt](requirements.txt), código [`auth_service`](./auth_service/), [Compose base](../../../infra/docker-compose.yml), [contratos/rotas](../../../docs/API_FLUXOS_DADOS_MAIN.md). As versões abaixo são **pins declarados**, não teste de runtime no computador.

## Cadastro verificado por e-mail (etapa atual)

A `main` exige código de seis dígitos antes de emitir JWT e criar conta para cadastros **locais**. O novo módulo [`auth_service/email_verification.py`](auth_service/email_verification.py) faz normalização conservadora de e-mail, telefone brasileiro/internacional E.164, geração de código aleatório, HMAC-SHA256, validade 10 min, máximo 5 tentativas, cooldown de 60 s e envio SMTP **somente via TLS validado**.

| Rota interna | Uso |
| --- | --- |
| `POST /signup/start` | Recebe nome, usuário, CPF, e-mail obrigatório, telefone opcional e senha; guarda cadastro pendente e envia código |
| `POST /signup/verify` | Confirma o OTP; cria `customers/users/accounts` com `email_verified=true` e emite sessão |
| `POST /signup/resend` | Reenvia após cooldown, invalidando o código anterior |
| `POST /signup` | Rota histórica **bloqueada (409)** no Compose normal; disponível apenas em fixtures explícitas de testes |

`auth_service/repositories.py` usa a tabela `email_signup_challenges` criada por [`005_email_signup.sql`](../../../db/mariadb/005_email_signup.sql); novas instâncias a recebem no init MariaDB e volumes existentes recebem a migração aditiva [`migrate-email-signup.sh`](../../../scripts/migrate-email-signup.sh) durante o instalador HTTPS. Google OAuth com e-mail verificado permanece separado do fluxo OTP local.

**SMTP obrigatório para novos cadastros:** `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_SECURITY` no `infra/.env`, encaminhadas somente ao Auth Service. Sem provedor real, HTTP 503 na tentativa de iniciar o cadastro. **Nunca imprimir códigos, senhas SMTP ou JWT nos logs.**

[Documentação detalhada e passo a passo de SMTP](../../../docs/EMAIL_VERIFICATION_SMTP.md) · [Testes unitários](tests/unit/test_email_verification.py) · [Integração MariaDB/SMTP fake](tests/integration/test_email_signup.py).

## 1. Função e fluxo no CJ-PROJECT

**Responsabilidade:** Cadastro, login, emissão de tokens JWT HS256, sessões, bcrypt e OAuth Google opcional. A requisição externa chega via `https://cjbank.com` → TLS-edge → firewall Nginx → gateway Nginx → este serviço na porta `3000/tcp` (não publicada no host).

- Prefixos externos atendidos pelo gateway: `/api/auth/`.
- Persistência direta: **sim, via MariaDB e asyncmy**.
- Tokens: emite/valida JWT via biblioteca comum.
- Dados principais: customers, users, auth_sessions, auth_access_events.
- Réplicas base declaradas no Compose: **2**, com `deploy.replicas: 2` e health `/health`. O status healthy testa disponibilidade básica, não operações bancárias end-to-end.
- Métricas `/metrics`: biblioteca comum `aurora_common` e `prometheus-client`; scrape via Prometheus `auth-service`. Não expor a rota de métricas pela borda pública.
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
| `PyJWT[crypto]` | `2.15.1` |
| `cryptography` | `50.0.2` |
| `bcrypt` | `4.2.1` |
| `httpx` | `0.28.1` |
| `prometheus-client` | `0.26.0` |

O requirements de desenvolvimento (`requirements-dev.txt`) e o `pyproject.toml` contêm ferramentas de testes/lint; dependências Python transitivas e imagem de SO **não estão integralmente fixadas por hash**. Consulte [catálogo de versões](../../../docs/VERSOES_DEPENDENCIAS_MAIN.md).

## 3. Módulos e suas responsabilidades

| Módulo | Aplicação |
| --- | --- |
| [`__init__.py`](./auth_service/__init__.py) | Inicialização do pacote Python |
| [`__main__.py`](./auth_service/__main__.py) | Inicialização do servidor Uvicorn |
| [`domain.py`](./auth_service/domain.py) | Entidades e invariantes de negócio |
| [`errors.py`](./auth_service/errors.py) | Erros específicos do serviço |
| [`google_client.py`](./auth_service/google_client.py) | Fluxo HTTP OAuth Google |
| [`google_oauth.py`](./auth_service/google_oauth.py) | Verificação de ID token/JWKS do Google |
| [`main.py`](./auth_service/main.py) | Entrypoint/montagem de FastAPI, lifespan e dependências |
| [`metrics.py`](./auth_service/metrics.py) | Métricas Prometheus do serviço |
| [`models.py`](./auth_service/models.py) | Modelos de dados |
| [`passwords.py`](./auth_service/passwords.py) | Hash e verificação de senhas bcrypt |
| [`payloads.py`](./auth_service/payloads.py) | Validação/parsing de requisição |
| [`ports.py`](./auth_service/ports.py) | Interfaces/protocolos entre camadas |
| [`repositories.py`](./auth_service/repositories.py) | Consultas e persistência MariaDB |
| [`routes.py`](./auth_service/routes.py) | Roteador de endpoints (contratos HTTP) |
| [`services.py`](./auth_service/services.py) | Regras de negócio e autorização |
| [`settings.py`](./auth_service/settings.py) | Pydantic Settings e variáveis de ambiente |

Foram identificados 16 arquivos auxiliares de testes/qualidade nesse pacote. Testes reais ficam em `tests/unit` e `tests/integration`, quando presentes; o banco de testes deve ser **isolado** da stack persistente.

## 4. Rotas declaradas no router principal

| Método HTTP | Path **interno** do serviço |
| --- | --- |
| `GET` | `/health` |
| `POST` | `/login` |
| `POST` | `/signup` |
| `PUT` | `/password` |
| `GET` | `/google` |
| `GET` | `/google/callback` |

O prefixo público **não deve ser concatenado cegamente** ao path interno: o Nginx remove/reescreve `/api/auth/`, e a API de contas também recebe `/api/pix/`. Algumas rotas adicionais estão em `admin.py` e módulos de extensão; para a relação exaustiva consulte [API e fluxo dos dados](../../../docs/API_FLUXOS_DADOS_MAIN.md).

## 5. Ambiente, banco e segurança

- Variáveis encaminhadas pelo Compose e/ou lidas no código: PORT, JWT_SECRET, JWT_EXPIRES_IN, DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, MARIADB_DATABASE, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_CALLBACK_URL, PORTAL_BASE_URL.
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
dc ps auth-service
dc logs --tail=100 auth-service
curl --noproxy '*' -fsS https://cjbank.com/api/auth/health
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