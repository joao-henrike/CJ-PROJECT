# Arquitetura — Banco Aurora (MVP, Sprint 1)

## Visão geral

Este ambiente simula um banco fictício ("Banco Aurora") para o **Cenário 1 —
Banco** do Projeto Integrador IV. Ele é dividido em dois planos de rede
Docker, isolados entre si:

- **`bank_net`** (plano transacional): gateway, portal, auth-service,
  accounts-api, payments-service e banco de dados. O `load-generator` pertence
  à rede transacional, mas é ativado somente pelo perfil Compose `loadtest`.
- **`observability_net`** (plano de observabilidade): Prometheus,
  Alertmanager, node-exporter, cAdvisor, Loki, Promtail, Grafana.

O **Prometheus** é o único serviço com uma perna em cada rede — ele precisa
alcançar o plano transacional para coletar métricas, mas o restante da
stack de observabilidade fica isolado do plano transacional. Essa segmentação
não é só "boa prática genérica": ela reduz a superfície de ataque do plano
transacional (que é o que teria dado real de cliente em produção) caso o
plano de observabilidade seja comprometido, e vice-versa.

## Diagrama de conexões

```mermaid
flowchart TB
    Browser["Cliente (navegador)"] -->|"HTTP :8080"| GW["gateway (Nginx)"]

    subgraph Transacional [Plano transacional - bank_net]
        GW -->|"/"| Portal["portal"]
        GW -->|"/api/auth/*"| Auth["auth-service"]
        GW -->|"/api/accounts/*"| Accounts["accounts-api"]
        GW -->|"/api/payments/*"| Payments["payments-service"]
        Payments -->|"debita conta (JWT repassado)"| Accounts
        Auth -->|"SQL"| DB[("PostgreSQL")]
        Accounts -->|"SQL"| DB
        Load["load-generator (perfil loadtest)"] -->|"trafego sintetico"| GW
    end

    subgraph Observabilidade [Plano de observabilidade - observability_net]
        Prom["prometheus"] -->|"alertas"| AM["alertmanager"]
        NE["node-exporter"]
        CA["cadvisor"]
        Loki["loki"]
        Promtail["promtail"]
        Graf["grafana"] -->|"query"| Prom
        Graf -->|"query"| Loki
        Promtail --> Loki
    end

    Prom -.->|"scrape /metrics"| Auth
    Prom -.->|"scrape /metrics"| Accounts
    Prom -.->|"scrape /metrics"| Payments
    Prom -.->|"scrape /metrics"| Portal
    Prom -.->|"scrape"| NE
    Prom -.->|"scrape"| CA
    Alloy -.->|"arquivos json-file do Docker (somente leitura)"| GW
```

## Por que os serviços se conectam assim

- **Gateway como único ponto de entrada**: o cliente nunca fala direto com
  `auth-service`, `accounts-api` ou `payments-service` — só com o Nginx, que
  faz *prefix stripping* (`/api/accounts/transfers` → o accounts-api recebe
  `/transfers`). Isso centraliza o ponto de observação de tráfego externo.
- **`payments-service` não duplica lógica de saldo**: um pagamento de boleto
  é, internamente, uma transferência para a conta de sistema `BILLERS-0`.
  O `payments-service` repassa o JWT do cliente sem alteração — quem
  valida e aplica a regra de saldo continua sendo o `accounts-api`. Isso
  evita ter duas fontes de verdade sobre saldo.
- **A conta de origem nunca vem do cliente**: tanto em `/transfers` quanto
  em `/balance/me`, a conta é sempre derivada do `customerId` dentro do JWT
  validado — nunca de um parâmetro que o cliente poderia manipular.
- **Prometheus faz scrape direto dos serviços** (não através do gateway),
  porque métricas são dado operacional interno, não tráfego de cliente.

## Rotas da API (plano transacional)

Todas passam pelo gateway; nenhuma aceita a conta de origem vinda do cliente.

| Método | Rota (via gateway) | Serviço | Auth | O que faz |
|---|---|---|---|---|
| POST | `/api/auth/login` | auth-service | — | Valida credenciais (login local) e emite JWT |
| POST | `/api/auth/signup` | auth-service | — | Cadastra cliente novo (nome, CPF opcional, usuário, senha) e já retorna token |
| GET | `/api/auth/google` | auth-service | — | Inicia o login com Google (redireciona para o Google) |
| GET | `/api/auth/google/callback` | auth-service | — | Callback do Google; cria cliente no primeiro login e redireciona ao app com o token |
| GET | `/api/accounts/me` | accounts-api | JWT | Perfil do titular + dados da conta |
| GET | `/api/accounts/balance/me` | accounts-api | JWT | Saldo da conta do titular |
| GET | `/api/accounts/transactions` | accounts-api | JWT | Extrato paginado (`limit`, `offset`, `kind`) |
| GET | `/api/accounts/transactions/:id` | accounts-api | JWT | Comprovante de uma transação |
| GET | `/api/accounts/lookup/:conta` | accounts-api | JWT | Confirma destinatário antes de transferir |
| POST | `/api/accounts/transfers` | accounts-api | JWT | Transferência atômica (`destIdentifier` = nº da conta OU chave Pix) |
| POST | `/api/payments/create` | payments-service | JWT | Pagamento (transferência para `BILLERS-0`) |
Todas as operações financeiras `POST` exigem o cabeçalho `Idempotency-Key` (UUID recomendado). A mesma chave
para o mesmo payload devolve o resultado anterior sem repetir o débito; reuso com payload/contexto diferente
retorna `422`. A retenção da chave é de 24 horas.
| GET | `/health`, `/metrics` | todos | — | Health check e métricas Prometheus |

Decisões de segurança embutidas nessas rotas:

- O campo `kind` (`transfer`/`payment`) é **derivado no servidor** pela conta
  de destino — o cliente não falsifica a classificação de uma operação.
- `/transactions/:id` de outra pessoa retorna **404, não 403**: o sistema não
  confirma sequer que a transação existe.
- `/lookup/:identifier` aceita número de conta **ou chave Pix** (CPF, e-mail
  ou aleatória — tabela `pix_keys`, migração `002_pix_keys.sql`) e devolve o
  nome do titular **mascarado** (`Cliente T**** D***`).
  Confirmar o destinatário é necessário para evitar transferência para conta
  errada, mas devolver o nome completo transformaria a rota em ferramenta de
  enumeração de titulares. O mascaramento é o meio-termo — e a rota continua
  exigindo sessão válida, o que limita quem consegue varrer.

## Telas do portal (cliente final)

`/` é a home pública. `/app.html` é o app autenticado, com roteamento por hash
e layout diferente por plataforma: **navegação lateral no desktop** (≥860px) e
**barra inferior fixa no celular**, com `safe-area-inset` para aparelhos com
notch e `font-size: 16px` nos campos para evitar zoom automático no iOS.

Rotas do app: `#/inicio` (saldo, atalhos, últimos movimentos), `#/transferir`
(duas etapas: dados → confirmação do destinatário), `#/pagar`, `#/extrato`
(paginado, filtro por tipo), `#/comprovante/:id` e `#/perfil`.

## Mapeamento: ativos → KPIs/KRIs (Cenário Banco)

| Ativo / evento | KPI ou KRI alimentado | Como é medido no MVP |
|---|---|---|
| `up{job=...}` de portal/auth/accounts/payments | Disponibilidade dos canais digitais | Painel "Disponibilidade" (Prometheus `up`) |
| `bank_transfers_total{status}` | % de transações concluídas com sucesso | Painel "% transferências com sucesso" |
| `bank_http_request_duration_seconds` | Tempo médio de resposta da API | Painel "Tempo médio de resposta" |
| `bank_login_attempts_total{result="failure"}` | Nº de autenticações suspeitas (KRI) | Painel "Logins malsucedidos" + alerta `PicoDeAutenticacoesMalsucedidas` |
| `bank_transfers_total{status="failed"}` | Taxa de incidentes/transações acima do esperado | Alerta `TaxaDeErroAltaTransferencias` |
| `container_cpu_usage_seconds_total`, `container_memory_usage_bytes` | Saúde de infraestrutura (CPU/memória) | Painéis de CPU/memória por contêiner (cAdvisor) |
| Logs JSON de todos os serviços | Evidências / rastreabilidade de incidentes | Painel de logs (Loki), rotulado por `container` |

Os 4 painéis sugeridos no documento do cenário ("Saúde dos canais digitais",
"Transações e comportamento anômalo", "Incidentes e fraude simulada",
"Riscos e controles prioritários") **não têm mapeamento 1:1** com as 5 visões
obrigatórias do manual do projeto (executiva, infraestrutura/desempenho,
segurança/incidentes, vulnerabilidades/riscos, governança/conformidade). O
dashboard `overview.json` deste MVP cobre principalmente as duas primeiras
visões obrigatórias; **segurança/incidentes** (parcialmente, via KRIs de
login), **vulnerabilidades/riscos** e **governança/conformidade** ainda
precisam de painéis dedicados — previsto para os dashboards v0.2/v1.0
(Sprints 2 e 3), quando houver registro de riscos, vulnerabilidades e
controles para alimentá-los.

## O que é MVP (Sprint 1) vs próximos passos

**Entregue neste MVP (Sprint 1 — Construir):**
ambiente funcional completo, dashboard v0.1 com KPIs iniciais, logs
centralizados e alertas básicos testáveis. O tráfego sintético é um modo
opcional de laboratório, ativado pelo perfil Compose `loadtest`.

**Entregue nesta rodada (parte do Sprint 2 — Analisar):**
cenário de incidente simulado e executado (indisponibilidade do
accounts-api, MTTD/MTTR reais medidos via Prometheus — ver
`docs/incidente-simulado.md`), com achados já convertidos em recomendações
de risco.

**Ainda não entregue (Sprint 2 — Analisar):**
baseline formal de comportamento normal ao longo do tempo, testes de
vulnerabilidade adicionais, registro de riscos completo com
probabilidade/impacto formal, KRIs adicionais, dashboard v0.2, execução
real (não só desenhada) do Incidente 2.

**Ainda não entregue (Sprint 3 — Integrar e Comunicar):**
casos de uso de detecção documentados, conformidade/gaps de controle,
dashboard v1.0 com as 5 visões obrigatórias completas, relatório
técnico-executivo, defesa em banca.


## Cadastro e login com Google

- **`/signup`**: cria `customers` + `users` + `accounts` numa única transação
  atômica (`AuthService._provision`, reaproveitada pelo login Google).
  Conta nova começa com **saldo zero** (realista — banco não presenteia
  dinheiro na abertura de conta) e número de conta sequencial
  (`account_number_seq`, migração `003_signup_oauth.sql`).
- **CPF é opcional** e, quando informado, validado pelo algoritmo de dígito
  verificador (módulo 11) — mesma regra usada por qualquer sistema brasileiro
  real. Login via Google não coleta CPF neste MVP (seria uma etapa de
  "completar cadastro" numa aplicação real, por exigência de KYC).
- **Login com Google** segue o fluxo OAuth2 Authorization Code padrão. O
  parâmetro `state` é um JWT de curta duração (5 min) assinado com o mesmo
  `JWT_SECRET` e vinculado ao navegador por cookie `HttpOnly`/`SameSite=Lax`,
  com consumo único no callback. Isso impede login CSRF/account swapping por
  reaproveitamento de um state de outro navegador. `auth_provider` (`local`/`google`)
  e `google_sub` no schema garantem, com `CHECK` constraints, que uma conta
  sempre tem as credenciais certas para o tipo de login que usa.
- **Sem credenciais Google configuradas**, `/google` e `/google/callback`
  respondem `501` em vez de derrubar o serviço — login local e cadastro
  continuam funcionando normalmente. Ver `infra/.env.example` para o passo a
  passo de como obter `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` no Google
  Cloud Console.

## Arquitetura de redundância (revisão pós-MVP)

A pedido explícito, a arquitetura foi reforçada para ter redundância real,
não só um monólito por trás de um proxy:

- **Separação física frontend/backend**: `apps/frontend/` (só interface) e
  `apps/backend/{auth-service,accounts-api,payments-service}/` (só lógica
  de negócio) — nenhum código compartilhado entre eles, cada um com seu
  próprio Dockerfile e ciclo de vida.
- **Réplicas reais**: `frontend`, `auth-service`, `accounts-api` e
  `payments-service` sobem com `deploy.replicas` (2 réplicas de base cada,
  accounts-api pode chegar a 6). Se uma réplica cair, as outras continuam
  servindo — sem esse serviço específico ficar fora do ar.
- **Load balancing dinâmico de verdade**: o `nginx.conf` do gateway não usa
  mais um `upstream {}` estático (que resolve o DNS uma vez, no início, e
  nunca mais). Usa `resolver 127.0.0.11` (DNS interno do Docker) combinado
  com `proxy_pass` via variável — isso força o Nginx a reconsultar quais
  réplicas estão vivas a cada 10s, e distribuir requisições entre todas
  elas.
- **Auto-scaler real** (`apps/autoscaler/`): roda como processo no host, não como
  contêiner privilegiado. A cada 20s, consulta o Prometheus pela taxa de requisições
  por réplica e, se ultrapassar o limiar, executa `docker compose up --scale` usando
  o Docker CLI do operador. Nenhum contêiner recebe o Docker socket.
- **Kubernetes documentado como evolução** (`k8s/` +
  `docs/kubernetes-migration.md`): os mesmos conceitos (réplicas, load
  balancing, auto-scaling), só que usando os mecanismos nativos do
  cluster (`Deployment`, `Service`, `HorizontalPodAutoscaler`, `Ingress`)
  em vez de peças montadas à mão. Pensado para o Container Cluster da
  Binario Cloud, que o próprio manual do curso recomenda.

**O que não é redundante, de propósito**: o `db` (Postgres) continua sendo
uma única instância — replicação real de banco relacional (Patroni ou
operador equivalente) é um projeto à parte, fora do escopo deste MVP. Isso
está registrado como limitação conhecida, não escondido.

**Verificação — o que foi testado de verdade e o que não foi**

- **Auto-scaler — verificado com dado real.** Rodei o `index.js` de verdade
  contra um Prometheus real (v2.53.0, mesma versão do compose) coletando
  métricas de um `accounts-api` real, com um `docker` CLI-espião no lugar do
  Docker (não há Docker no ambiente onde desenvolvi). Confirmado: lê o RPS
  real do Prometheus (`bank_http_requests_total`), lê o número de réplicas
  pela saída de `docker compose ps --format json`, decide corretamente
  (não escala com tráfego baixo; escala com limiar excedido) e monta o
  comando exato: `docker compose -f ... up -d --scale accounts-api=3
  --no-recreate accounts-api`. **Não foi testado**: o efeito real desse
  comando sobre um daemon Docker de verdade — só que o comando é o certo.
- **Load balancing dinâmico do Nginx — sintaxe validada, roteamento ao vivo
  não reconfirmado nesta rodada.** `nginx -t` passa. O padrão (`resolver`
  + `proxy_pass` com variável) é o documentado pelo próprio Nginx para
  resolver DNS dinamicamente; o roteamento equivalente (com config
  estática) foi testado exaustivamente antes. Durante os testes descobri
  que os travamentos que eu tinha no ambiente de desenvolvimento eram por
  eu invocar `nginx` fora do Docker sem `daemon off;` — a imagem oficial
  `nginx:alpine` já roda com `daemon off;` por padrão, então isso **nunca
  foi um risco pro projeto**, só pro meu jeito de testar.
- **Gateway redundante — adicionado, com um limite honesto.** Agora existem
  `gateway` (porta 8080) e `gateway-standby` (porta 8090), ambos com
  healthcheck real (`/gateway-health`). Isso dá **failover manual** e um
  ponto de partida para DNS round-robin — mas o Compose sozinho não
  consegue expor as duas instâncias numa única URL sempre-no-ar; isso
  exige um balanceador de camada 4 na frente (ou Kubernetes, onde o
  Ingress faz exatamente isso). Não estou vendendo isso como HA completo.

## Testes automatizados

Os três serviços do backend (Python) têm testes em `apps/backend/<serviço>/tests/`
(`pytest`): `unit/` roda sem banco; `integration/` roda contra Postgres de
verdade (sem mocks de banco), exceto o `payments-service`, cujo upstream
(`accounts-api`) é simulado com `httpx.MockTransport`. Cobrem, entre outras coisas:

- autenticação (login válido/inválido, token ausente/forjado);
- transferência com sucesso, saldo insuficiente, conta/chave inexistente,
  auto-transferência, payload inválido;
- resolução de destino por número de conta **e** por chave Pix (CPF, e-mail);
- classificação correta de pagamento vs. transferência;
- **concorrência**: duas transferências simultâneas que juntas excederiam o
  saldo — exatamente uma deve suceder (valida o `SELECT ... FOR UPDATE`);
- extrato: filtro por tipo, paginação, e isolamento (cliente nunca vê
  transação alheia);
- comprovante: dono e contraparte acessam, terceiro recebe 404 (não 403);
- **sem deadlock** em transferências cruzadas simultâneas (A→B e B→A);
- compatibilidade de tokens emitidos pelo backend antigo (`sub` numérico), formatos
  de data/ids do JSON, rótulos das métricas e rejeição de entradas malformadas.

Rodar (contra um banco de **teste dedicado**, nunca o usado para demonstração):

```bash
# opção 1 — Postgres efêmero + todos os testes, num comando
docker compose -f infra/docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from backend-tests

# opção 2 — local (Python 3.12 + um banco de teste com as 3 migrações aplicadas)
for f in db/migrations/*.sql; do psql -d banco_aurora_test -f "$f"; done
cd apps/backend && pip install -r requirements-test.txt
DB_HOST=localhost DB_USER=bank_admin DB_PASSWORD=<sua_senha> DB_NAME=banco_aurora_test sh run-tests.sh
```

Os 54 testes de integração do backend antigo (22 `auth-service` + 7 OAuth + 25
`accounts-api`) foram portados 1:1; a matriz de equivalência e o estado de
validação desta migração estão em `docs/backend-python-migration.md`.
