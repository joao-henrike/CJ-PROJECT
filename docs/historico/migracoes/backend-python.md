# Migração do backend: JavaScript → Python

> **Documentação técnica consolidada (03/11/2026):** [índice atualizado, diagramas Draw.io, operação, serviços, segurança e validação](../../README.md). Este guia histórico/especializado permanece disponível e foi preservado.

Registro das decisões, das diferenças em relação ao backend Node e — com a mesma
ênfase — **do que foi e do que não foi validado**. Para uso no dia a dia do backend
novo, veja [`apps/backend/README.md`](../../../apps/backend/README.md).

> **Nota de contexto (outubro de 2026):** este documento é um registro histórico da migração Node → Python, escrito quando o banco transacional ainda era PostgreSQL. O estado atual usa MariaDB 11.4 no CJ Bank; o PostgreSQL que permanece no Compose guarda apenas metadados/histórico do próprio Zabbix. Referências aqui a `pg`, `psycopg`, `db/init`, manifests PostgreSQL e testes contra PostgreSQL descrevem aquela etapa antiga, não são instruções de operação da migração atual. Consulte o README do backend e `docs/architecture.md` para o estado atual.

## 1. Escopo

| Migrado para Python | Mantido como está (e por quê) |
|---|---|
| `apps/backend/auth-service` | `apps/frontend` — servidor estático do portal; fora do pedido |
| `apps/backend/accounts-api` | `apps/autoscaler`, `apps/load-generator` — ferramentas operacionais sem regra de negócio; só consomem contratos HTTP e métricas, que foram preservados |
| `apps/backend/payments-service` | `apps/gateway` (Nginx), monitoramento, banco (`db/init`) — sem alteração |

Removidos: o código JS do backend (`app.js`, `index.js`, `package.json`, `test/`, Dockerfiles antigos) e as
cópias órfãs `apps/auth-service`, `apps/accounts-api`, `apps/payments-service` — eram **byte a byte idênticas**
a `apps/backend/*` (verificado com `diff -r`) e nenhum arquivo de build/deploy as referenciava. `apps/portal`
(cópia idêntica de `apps/frontend`) foi mantida por ser frontend; vale removê-la em separado.

Na etapa histórica da migração Node → Python, o schema base e os dados de seed foram mantidos compatíveis. O esquema transacional e os scripts de inicialização foram posteriormente consolidados em `db/mariadb/`; as instruções atuais para volumes MariaDB estão em [`apps/backend/README.md`](../../../apps/backend/README.md).

## 2. Decisões de arquitetura e de stack

| Antes (Node) | Agora (Python) | Justificativa |
|---|---|---|
| Express 4 | **FastAPI** sobre Uvicorn | O Node é assíncrono (event loop); o equivalente direto é ASGI. FastAPI é o padrão consolidado, tipado e com injeção de dependências. 1 worker por contêiner, como antes (a escala é por réplica; cabe nos limites de 256Mi/192Mi do K8s — *não medido*, ver §6). |
| `pg` (SQL cru, pool de 10) | **psycopg 3** assíncrono + `psycopg-pool` (máx. 5 por processo) | O código já era SQL puro; um ORM seria camada nova sem ganho. O SQL foi portado com o mesmo texto. |
| `jsonwebtoken` | **PyJWT** | Equivalente direto. |
| `bcryptjs` | **bcrypt** | Hashes `$2a$`/`$2b$` do Node continuam válidos (verificado: o hash do seed confere com `teste123`). |
| `prom-client` | **prometheus_client** | Mesmos nomes, labels e buckets. |
| `google-auth-library` | **PyJWT[crypto]** (JWKS do Google) + **httpx** | PyJWT já é dependência; evita trazer `google-auth` + `requests` + cachetools etc. Checa assinatura RS256, emissor, audiência e validade. `google-auth` seria alternativa válida. |
| `fetch` | **httpx** | Permite prazo explícito (o `fetch` não tinha). |
| `process.env` solto | **pydantic-settings** | Configuração tipada, validada na subida, com falha clara. |
| `node:test` + `supertest` | **pytest** / `unittest` + `TestClient` | — |

**Camadas** (`routes → services → ports ← repositories`): as regras de negócio não importam FastAPI, psycopg,
bcrypt nem Prometheus — dependem de `Protocol`s. Isso mantém o SQL num só lugar e permitiu testar as regras
(transferência, login, cadastro, OAuth) com dublês em memória. **Biblioteca compartilhada** `aurora_common`
(logs, métricas, erros, JWT, pool): elimina o código que estava triplicado nos três `app.js`; não contém
regra de negócio. O custo é que o contexto de build do Docker passou a ser `apps/backend`.

**Validação por funções puras tipadas** (`payloads.py`, `params.py`), não por modelos Pydantic de requisição:
o contrato exige leniência específica (`limit` inválido cai no padrão em vez de dar erro; `100.0` em JSON é
inteiro; campos ausentes **contam métricas** em `bank_login_attempts_total`/`bank_transfers_total`). Modelos
Pydantic responderiam 422 antes de a rota rodar, perdendo esses efeitos. Pydantic é usado onde encaixa:
configuração.

## 3. Equivalência de contratos

Preservados: os endpoints e métodos e os nomes de campos JSON (camelCase); o comprovante ganhou o campo aditivo `billerName` para devolver o beneficiário salvo, (`id`
numérico; `balanceCents` inteiro), formato de data (`2026-09-15T03:29:00.123Z`, idêntico ao `toISOString()`),
**todas as mensagens de erro** (o frontend as exibe na tela), códigos de status, redirects 302 do OAuth (com
token no *fragmento* da URL), `404 {"error":"rota nao encontrada"}` inclusive para método errado, nomes e labels
das métricas `bank_*` (contando `/health` e `/metrics`, como o autoscaler espera), formato e nomes de eventos
dos logs, portas, `/health`, variáveis de ambiente existentes, ausência de rate limiting no `/login`
(intencional — `security/README.md`) e a regra do OAuth "Google desligado → 501".

Os 54 testes do Node foram portados 1:1, na mesma ordem e com os mesmos nomes (snake_case):
`auth.test.js` (22) → 4 unitários de CPF em `tests/unit/test_cpf.py` + 18 em `integration/test_auth.py`;
`google-oauth.test.js` (7) → `integration/test_google_oauth.py`; `accounts.test.js` (25) →
`integration/test_accounts.py`. Única mudança de fundo: CPFs/usernames únicos por execução e linha de base de
cada tipo de transação, para a suíte poder rodar de novo no mesmo banco (no original o CPF era fixo).

## 4. Diferenças deliberadas (e a razão técnica de cada uma)

**Segurança e robustez**

1. **Compatibilidade de tokens na virada.** O PyJWT ≥ 2.10 rejeita `sub` numérico e `iat` no futuro, mas o
   `jsonwebtoken` nunca validou isso; sem tratamento, todo token de 1h emitido pelo Node quebraria. As duas
   verificações foram desligadas; tokens novos levam `sub` como string (RFC 7519). Ninguém lê `sub`.
2. **JWT mais estrito**: só HS256 (antes: HS256/384/512), `exp` obrigatório e `customerId` inteiro obrigatório.
   O `state` do OAuth precisa de `purpose=oauth_state` — antes, um token de acesso servia de `state`.
3. **Login em tempo ~constante**: usuário inexistente também executa um bcrypt (antes, só havia custo para
   usuário existente, o que permitia enumerar usernames por tempo de resposta).
4. **Sem deadlock em transferências cruzadas**: as duas contas são travadas sempre em ordem crescente de `id`
   (antes: origem, depois destino — A→B e B→A simultâneas podiam travar uma na outra e uma falhava com 500).
   O saldo continua sendo lido *depois* da trava (`SELECT … FOR UPDATE`).
5. **Corrida no cadastro → 409**, não 500: a violação de unicidade do banco é traduzida na mesma resposta
   da checagem prévia.
6. **Entrada extrema vira 400** em vez de 404/500 acidentais: tipos errados, `amountCents` acima de BIGINT,
   `billerName` > 120, `fullName` > 120, `username` > 60, `documentId` > 20 (os limites são os das colunas).
7. **Erros de corpo em JSON**: JSON malformado → `400`, corpo > 100 KiB → `413` (antes: HTML do Express;
   o limite é o mesmo padrão do `express.json()`).
8. **`/health` com 503 não repassa a mensagem do banco** (`error` genérico; o detalhe vai para o log) e
   `X-Real-IP` só é aceito nos logs se for um IP válido. `/docs`, `/redoc`, `/openapi.json` desligados;
   cabeçalho `X-Powered-By` deixa de existir; imagens rodam **sem root**.
9. **Logs sem dados do usuário em erros**: o texto completo do psycopg inclui `DETAIL: Key (document_id)=(…)`,
   então só a mensagem principal é registrada; valores gigantes são truncados em 500 caracteres.
10. **`payments-service` com prazo de 10 s** (`ACCOUNTS_API_TIMEOUT_SECONDS`) → 502 se estourar. E não recebe
    mais o `JWT_SECRET` (compose e K8s): nunca o usou.
11. **Métricas**: rota não casada usa `rota="unmatched"` (antes, o path cru: cardinalidade ilimitada para
    qualquer scanner). Métricas de runtime têm nomes padrão do Python (`process_*`, `python_*`) em vez de
    `bank_process_*`/`nodejs_*` (nenhum painel/alerta as usa). O label `le` dos buckets sai como `1.0`/`2.0`/`5.0`
    em vez de `1`/`2`/`5` (nada no repositório seleciona `le` literalmente; `histogram_quantile` não se importa).

**Pequenos ajustes de comportamento**

12. `lookup` dá prioridade ao número de conta sobre a chave Pix — a mesma ordem usada ao transferir (antes:
    `UNION` + `LIMIT 1` sem `ORDER BY`, ordem indefinida num choque raro). Desempates determinísticos em extrato
    (`created_at DESC, id DESC`) e chaves Pix.
13. `JWT_EXPIRES_IN`: número puro = **segundos** (no `jsonwebtoken`, a string `"3600"` virava 3,6 s).
14. `limit` fracionário (`3.7`) é truncado (antes: erro 500); `offset` tem teto de 2³¹−1.
15. Rotas com barra final (`/health/`) passam a dar 404 (o Express aceitava; o redirect do Starlette vazaria o
    host interno na resposta).
16. Login Google: nome truncado em 120 caracteres; `code` ausente vai direto ao redirect de falha, sem chamar o Google.
17. Novo log `unhandled_error` para exceções fora dos blocos tratados (o Node derrubava o processo com
    `unhandledRejection` quando `pool.connect()` falhava); desligamento gracioso (Uvicorn conclui as requisições
    em andamento ao receber SIGTERM — o Node encerrava na hora).

**Infra**: contexto de build dos três serviços agora é `apps/backend` (compose, e comandos em
`docs/kubernetes-migration.md`); os Deployments do K8s ganharam `DB_USER`/`DB_NAME` (o ConfigMap só tinha
`POSTGRES_USER`/`POSTGRES_DB`, e os serviços leem `DB_*` — problema que já existia).

## 5. Correções de segurança e confiabilidade adicionadas na branch `main`

Os gaps abaixo foram corrigidos nesta revisão:

- OAuth agora vincula o `state` ao cookie `HttpOnly; SameSite=Lax` do navegador e remove o cookie no callback.
- O CPF é normalizado para 11 dígitos antes de gravar/checar duplicatas. A migração cria índice único e para com mensagem clara se os dados existentes tiverem conflito.
- Transferências verificam o status das contas de origem e destino.
- Tentativas recusadas não aparecem para o destinatário; o titular de origem continua vendo a própria tentativa.
- Transferências e pagamentos aceitam `Idempotency-Key`, persistem a chave na transação e devolvem o mesmo resultado em replays válidos. Reutilizar a chave com dados diferentes retorna 409.
- O beneficiário informado para pagamento passa a ser armazenado e disponibilizado no comprovante.
- Segredos JWT vazios, curtos ou placeholders impedem o serviço de iniciar. O Compose exige senhas configuradas e as APIs usam o papel PostgreSQL `bank_app`, em vez do superusuário.
- O gateway limita requisições de autenticação, bloqueia métricas públicas e não grava query strings; os logs dos serviços evitam dados pessoais não necessários.
- Os serviços têm health checks no Compose, o autoscaler com acesso ao socket Docker é opt-in, e o Prometheus usa o nome real do serviço `frontend`.
- Uma rotina simples de migração para volumes existentes e um workflow de CI para testes automatizados foram adicionados.

**Limitações que permanecem deliberadamente explícitas:** o JWT HS256 ainda usa um segredo compartilhado entre APIs; o cabeçalho `Authorization` mantém a compatibilidade histórica de parsing; não há gerenciamento de chaves Pix para contas sem CPF; e o deploy Kubernetes precisa de domínio, certificado TLS e políticas de rede. O sistema ainda não tem alta disponibilidade real de PostgreSQL/gateway. Esses pontos exigem decisões de deploy/produto e não devem ser tratados como já resolvidos.

Os testes serão executados pela CI após o push; a existência do workflow não significa que seu resultado já seja verde.

## 6. Estado da validação — leia antes de fazer o deploy

O ambiente em que a migração foi feita **não tinha rede, Docker, Postgres, FastAPI, psycopg, bcrypt,
Pydantic, Uvicorn, prometheus_client, httpx nem pytest**. O que isso significa, sem eufemismo:

**Executado e aprovado** (Python 3.12.3, apenas stdlib + PyJWT 2.7 + `cryptography`):

- **194 testes unitários** (74 lib comum, 51 auth, 57 accounts, 12 payments) — regras de negócio completas
  (login, cadastro, OAuth, transferência, extrato, comprovante, lookup, pagamento) contra repositórios em
  memória, incluindo concorrência com travas por linha e o caso de deadlock.
- **Equivalência com o código original**: `maskName`, `displayHolder`, `kindFor`, o parsing de `limit`/`offset`/`:id`
  e `isValidCPF` foram **executados no Node 22** sobre um corpus (3.329 CPFs, entre eles 346 válidos) e as
  saídas comparadas com as do Python: **0 divergências**.
- **Teste de mutação manual**: 25 defeitos introduzidos de propósito nos serviços (inverter a ordem das travas,
  trocar 404 por 403, não debitar, omitir métrica etc.); 24 foram detectados de primeira. O que sobreviveu
  (a pré-checagem de CPF duplicado, que evita gastar um bcrypt) teve o teste reforçado e agora é detectado.
- **Verificador estático próprio** (nomes indefinidos, imports internos, keywords de dataclass) sobre **todos**
  os módulos, inclusive os que não consigo importar aqui; `py_compile` em tudo; YAML do compose/K8s válido; `bash -n`.
- **Smoke de fiação**: com as bibliotecas de terceiros trocadas por stubs (e **todo o código do projeto real**),
  importa cada módulo, monta os três apps com `create_app`, executa o `lifespan` (startup e shutdown) e confere
  que as rotas registradas são exatamente as do Node (8 + 6 + 3). Depois **chama diretamente as funções de rota**
  com uma `Request` falsa e os serviços reais (29 verificações: formato e ordem do JSON, status, métricas,
  `/health` sem vazar o erro do banco). Isso valida a fiação do *meu* código, não a semântica do FastAPI.
- **Auditoria de dependências por fecho de imports** — encontrou um defeito meu: `aurora_common.web` importava
  `aurora_common.security` (e, com ele, o PyJWT) só para definir a dependência de autenticação, e o
  `payments-service` importa `web` sem declarar PyJWT; a imagem dele **quebraria na subida** com
  `ModuleNotFoundError`, e nada acusava porque aqui o PyJWT está instalado. Corrigido (a autenticação foi para
  `aurora_common/auth.py`, importado só pelo `accounts-api`) e travado por `common/tests/test_packaging.py`, que também
  confere os `COPY` dos Dockerfiles, o usuário sem root e o compose.
- A verificação **RSA do ID token do Google** (emissor, audiência, expiração, assinatura forjada, confusão de
  algoritmo) com uma chave gerada no teste; a verificação de tokens legados; o hash do seed contra a `libc`.

**NÃO executado — risco real que continua aberto:**

- **Toda a camada HTTP (FastAPI/Starlette), o SQL contra Postgres, o `lifespan`/pool, o bcrypt, o
  pydantic-settings e o Uvicorn nunca rodaram.** Foram escritos e revisados linha a linha, e o contrato
  SQL ⇄ modelos é conferido por teste estático, mas **não há evidência de execução**.
- Os **108 testes de integração** (incluindo o port dos 54 originais e o teste de deadlock contra Postgres real)
  estão prontos, mas **não foram rodados**. Também não rodaram os 24 testes unitários que dependem de
  `bcrypt`/`pydantic-settings` (são pulados se a lib não existir).
- Build das imagens, `docker compose up`, Nginx, Prometheus/Grafana, Kubernetes — nada disso.
- Memória, CPU e latência dos novos processos (limite do K8s: 256Mi/192Mi) — **não medidos**.
- `ruff` e `mypy` não foram executados. As versões fixadas em `requirements.txt` foram escolhidas de memória e
  não puderam ser instaladas aqui; se algum pin não existir, o `pip install` falha de forma explícita.
  Em especial, a compatibilidade de tokens legados foi testada com PyJWT 2.7; a versão fixada nesta revisão é a 2.15.1. A atualização também incorpora as correções de segurança publicadas a partir da 2.13.0.

**Checklist de aceite (nesta ordem):**

1. `docker compose -f infra/docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from backend-tests`
   — espera-se tudo verde; qualquer falha aqui é, quase certamente, defeito da camada que não pude executar.
2. `cd infra && docker compose up -d --build && ../scripts/smoke-test.sh` (percorre o fluxo pelo gateway).
3. Conferir no Prometheus que os alvos estão `UP` e que o dashboard do Grafana popula (mesmos nomes de métrica).
4. `docker stats` sob carga (o `load-generator` já existe) para validar a memória por réplica.
5. Gerar um lock com hashes na CI (`uv pip compile --generate-hashes`).

## 7. Achados fora do escopo (não alterados)

- **A1 — Gateway (Nginx): suspeita forte, não verificada.** `location /api/auth/ { proxy_pass $auth_upstream/; }`
  usa *variável* no `proxy_pass`. Segundo a documentação do Nginx, com variável o URI informado no diretivo
  **substitui** o da requisição, e o prefixo não é removido: `/api/auth/login` chegaria ao serviço como `/`
  (404 `rota nao encontrada`). `docs/architecture.md` já diz que o roteamento dinâmico estava "sintaxe validada,
  roteamento ao vivo não reconfirmado". Não alterei porque não consigo testar o Nginx aqui. Teste:
  `curl localhost:8080/api/auth/health`. Patch sugerido (correto com ou sem a suspeita): por `location`,
  `rewrite ^/api/auth/(.*)$ /$1 break;` e `proxy_pass $auth_upstream;` (sem a `/` final). O `scripts/smoke-test.sh`
  detecta e explica esse caso.
- **A2 — Ingress do K8s** (`k8s/06-ingress.yaml`): usa `use-regex` com `path: /api/auth/(.*)`, mas não tem
  `nginx.ingress.kubernetes.io/rewrite-target: /$1`, então o prefixo chega ao serviço.
- **A3 — Prometheus**: o job `portal` aponta para `portal:3000`, mas o serviço do compose se chama `frontend`;
  o alvo fica DOWN e `ServicoIndisponivel` (`up{job=~"portal|…"} == 0`) dispara para ele.
- **A4 — Autoscaler**: gerencia `frontend`, mas o frontend expõe `servico="portal"`; a consulta
  `bank_http_requests_total{servico="frontend"}` nunca retorna dados.
- **A5 — `/metrics` e `/health` alcançáveis pelo gateway** (`/api/<serviço>/metrics`): expõe métricas internas
  publicamente; vale bloquear no Nginx.
- **A6 — Documentação**: citava contagens inconsistentes de testes (54 / "29+25" / "8+25"); corrigido
  (54 = 22 + 7 + 25), e o passo a passo antigo omitia a migração `003_signup_oauth.sql`.

## 8. Virada e reversão

Os contratos são os mesmos e **não há mudança de schema**, então a virada é trocar as imagens. Durante uma
virada gradual os dois backends coexistem: tokens do Node valem no Python (item 1), tokens do Python valem no
Node (HS256, `sub` string é aceito pelo `jsonwebtoken`), e hashes bcrypt valem nos dois sentidos.
A reversão é reimplantar as imagens anteriores — não há dados a desfazer.
