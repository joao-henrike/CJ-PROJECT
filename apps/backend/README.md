# Backend (Python)

Três serviços de API independentes — cada um com seu contêiner e imagem — mais uma
biblioteca interna compartilhada. Substituem os serviços Node/Express anteriores
**mantendo os mesmos contratos HTTP, métricas, logs e regras de negócio**
(registro completo em [`docs/backend-python-migration.md`](../../docs/backend-python-migration.md)).

| Serviço | Responsabilidade |
|---|---|
| `auth-service` | login, cadastro e login com Google (JWT) |
| `accounts-api` | saldo, extrato, consulta de destinatário e transferências (Pix) |
| `payments-service` | pagamento de contas (repassa o JWT ao `accounts-api`) |

Stack: **FastAPI** + Uvicorn, **Pydantic** (configuração), **psycopg 3** assíncrono com SQL puro,
**PyJWT**, **bcrypt**, **prometheus_client**, **httpx**. Python 3.12.

## Estrutura

```
apps/backend/
├── common/
│   ├── aurora_common/        # lib interna (sem regra de negócio): logs JSON, métricas, erros, JWT,
│   │                         #   pool/espera do banco, middlewares ASGI, montagem comum do app
│   ├── aurora_testing/       # helpers de teste (NÃO vão para as imagens de produção)
│   └── tests/
├── auth-service/             # idem accounts-api e payments-service:
│   ├── Dockerfile            #   contexto de build = apps/backend
│   ├── requirements.txt      #   runtime, versões fixadas
│   ├── requirements-dev.txt  #   + pytest, ruff, mypy
│   ├── auth_service/         #   o pacote
│   └── tests/{unit,integration}/
├── accounts-api/
├── payments-service/
├── Dockerfile.test           # imagem de testes (ver infra/docker-compose.test.yml)
├── run-tests.sh              # roda a suíte completa, serviço por serviço
└── pyproject.toml            # configuração compartilhada de ruff/mypy
```

Cada serviço segue as mesmas camadas, nesta ordem de dependência:

```
routes.py ──► services.py ──► ports.py (Protocols) ◄── repositories.py (SQL / psycopg)
   HTTP        regras de          contratos             única camada que fala com o banco
               negócio, logs,
               métricas
```

- **`routes.py`** só traduz HTTP ⇄ serviço (status, JSON, redirects).
- **`services.py`** concentra as regras e não importa FastAPI, psycopg, bcrypt nem Prometheus:
  depende de *ports* (`Protocol`), o que permite testar toda a regra de negócio com dublês em memória.
- **`repositories.py`** é o único lugar com SQL (sempre parametrizado, nenhum dado do cliente entra no texto da query).
- **`payloads.py` / `params.py` / `domain.py`** são funções puras (validação, parsing, regras de CPF/máscara/etc.).

## Configuração (variáveis de ambiente)

Validada na subida (`pydantic-settings`): se faltar algo obrigatório, o processo registra um log `fatal`
(`startup_error`, só com os **nomes** das variáveis, nunca os valores) e encerra com código 1.
Variável **vazia** equivale a **não definida** (o `docker-compose` repassa `${VAR}` como `""`).

| Variável | Serviços | Padrão | Observação |
|---|---|---|---|
| `PORT` | todos | `3000` | |
| `LOG_LEVEL` | todos | `INFO` | novo |
| `DB_HOST` / `DB_PORT` | auth, accounts | `localhost` / `5432` | |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME` | auth, accounts | — | obrigatórias |
| `JWT_SECRET` | auth, accounts | — | obrigatória; use ≥ 32 caracteres (senão, log `jwt_secret_weak`) |
| `JWT_EXPIRES_IN` | auth | `1h` | `30m`, `1h`, `7d`…; **número puro = segundos** (no `jsonwebtoken` era milissegundos) |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_CALLBACK_URL` | auth | vazias | as 3 juntas ligam o login Google; sem elas `/google*` responde 501 |
| `PORTAL_BASE_URL` | auth | `http://localhost:8080` | destino dos redirects do OAuth |
| `BILLERS_ACCOUNT_NUMBER` | accounts, payments | `BILLERS-0` | |
| `ACCOUNTS_API_URL` | payments | `http://accounts-api:3000` | |
| `ACCOUNTS_API_TIMEOUT_SECONDS` | payments | `10` | **novo**: antes não havia prazo |

O `payments-service` **não** recebe `JWT_SECRET`: ele nunca validou tokens (repassa o do cliente ao
`accounts-api`, que é quem valida).

## Rodando

Pelo Compose (modo normal do projeto): `cd infra && docker compose up -d --build`.

Local, para desenvolvimento (precisa de um Postgres com `db/init/*.sql` aplicados):

```bash
cd apps/backend
python -m venv .venv && . .venv/bin/activate
pip install -r accounts-api/requirements-dev.txt      # ou auth-service / payments-service
export DB_HOST=localhost DB_USER=bank_admin DB_PASSWORD=... DB_NAME=banco_aurora JWT_SECRET=$(openssl rand -hex 32)
cd accounts-api && PYTHONPATH=.:../common python -m accounts_api
```

## Testes

```bash
# tudo, com um Postgres efêmero (nada para instalar além do Docker)
docker compose -f infra/docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from backend-tests

# local: unitários sempre rodam; integração roda se DB_* estiver definido (senão é PULADA)
cd apps/backend && pip install -r requirements-test.txt && sh run-tests.sh
```

- **`tests/unit/`** — sem banco e sem rede. Regras de negócio com repositórios em memória (incluindo um
  banco falso com travas por linha para testar concorrência e **ausência de deadlock**), validação, JWT
  (inclusive tokens legados do Node), formatos, contrato SQL ⇄ modelos e configuração.
  Os testes `*_golden` comparam com **vetores gerados executando o código JavaScript original** (ver
  `accounts-api/tests/unit/golden/README.md`).
- **`tests/integration/`** — `auth-service` e `accounts-api` contra **Postgres real**; `payments-service`
  com o `accounts-api` simulado (`httpx.MockTransport`). `test_auth.py`, `test_google_oauth.py` e
  `test_accounts.py` são o port 1:1 dos 54 testes do Node; `test_contract.py` e `test_hardening.py` cobrem
  o que a migração acrescentou.
- Os testes de integração **escrevem dados** (transferências de verdade): use sempre um banco de teste.
  São reexecutáveis no mesmo banco (usernames/CPFs únicos por execução; saldos medidos por diferença).

Qualidade: `ruff check . && ruff format --check .` (configuração em `pyproject.toml`). O código é anotado
com tipos; `mypy` está configurado mas não faz parte do gate.

## Observabilidade

- **Métricas** em `GET /metrics`: `bank_http_requests_total` e `bank_http_request_duration_seconds`
  (labels `servico`, `rota`, `metodo`, `status`), `bank_login_attempts_total`, `bank_signups_total`,
  `bank_transfers_total`, `bank_payments_total` — mesmos nomes, labels e buckets de antes (o dashboard,
  os alertas e o autoscaler dependem deles). `/health` e `/metrics` também são contados, como sempre foram.
  Rota não casada (404) usa o label fixo `rota="unmatched"` (antes: o path cru, com cardinalidade ilimitada).
  As métricas de runtime agora têm os nomes padrão do Python (`process_*`, `python_*`).
- **Logs** em JSON no stdout: `{"level","service","event","timestamp",...campos}` (níveis
  `debug|info|warn|error|fatal`), igual ao formato anterior. Mensagens de erro de banco são reduzidas à
  mensagem principal, sem o `DETAIL` com valores (CPF, e-mail).

## Segurança (resumo)

Imagens rodam sem root; `/docs`, `/redoc` e `/openapi.json` desligados; erros inesperados viram
`500 {"error":"erro interno"}` sem detalhe; corpo limitado a 100 KiB (413); JWT só HS256, com `exp` e
`customerId` inteiro obrigatórios (o `state` do OAuth não serve como token de acesso, e vice-versa);
login em tempo ~constante (usuário inexistente também paga um bcrypt); SQL sempre parametrizado;
`/health` não expõe mensagens do banco. O gateway limita `POST /login` a 30 req/min por IP
(burst 10) e `POST /signup` a 10 req/min por IP (burst 5); excesso retorna `429` com `Retry-After: 60`.
Operações financeiras (`/transfers` e `/payments/create`) exigem `Idempotency-Key` válido. A chave é
persistida no PostgreSQL com fingerprint do payload; retries da mesma operação devolvem o resultado anterior
sem novo débito/crédito. Reuso da chave com payload/contexto diferente retorna `422`. A retenção documentada é
de 24 horas.
