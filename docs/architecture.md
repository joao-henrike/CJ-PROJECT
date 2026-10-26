# Arquitetura — Banco Aurora

## Visão geral

Este ambiente simula um banco fictício ("Banco Aurora") para o **Cenário 1 —
Banco** do Projeto Integrador IV. O Docker Compose separa a comunicação em
cinco redes com funções diferentes:

- **`edge_net`**: firewall HTTP e gateways; o firewall é a única entrada publicada da aplicação.
- **`client_net`** (interna): o gerador de carga alcança o firewall, sem rota direta para o gateway.
- **`bank_net`**: gateways, frontend, APIs e coleta de métricas do plano transacional; não inclui PostgreSQL.
- **`data_net`** (interna): PostgreSQL, auth-service, accounts-api e `postgres-exporter`. O exporter usa a role restrita `prometheus_exporter`/`pg_monitor` para leitura de métricas; gateway, payments-service e Zabbix não acessam o banco diretamente.
- **`observability_net`**: Prometheus, Alertmanager, node-exporter, cAdvisor, `postgres-exporter`, Grafana, Loki, Alloy e Zabbix (server, interface web, banco próprio e Agent 2).

Os containers têm IPs atribuídos dinamicamente e se descobrem pelo DNS interno
do Docker (`127.0.0.11`). As sub-redes e os gateways das bridges são registrados
em `infra/docker-compose.yml` e verificados por `scripts/test-network.sh`.

As conexões entre redes são intencionais: firewall entre `edge_net` e
`client_net`; gateways entre `edge_net` e `bank_net`; auth/accounts entre
`bank_net` e `data_net`; Prometheus e autoscaler entre `bank_net` e
`observability_net`; o Zabbix Agent 2 usa essas redes para checar endpoints internos e consultar o Loki, sem montar o socket Docker. O autoscaler e o Alloy mantêm acesso ao socket Docker por razões distintas, ambos com privilégio elevado. O autoscaler permanece opcional no perfil Compose `autoscaling`.

## Diagrama de conexões

```mermaid
flowchart TB
    Browser["Cliente (navegador)"] -->|"HTTP :8080"| FW["firewall HTTP (Nginx)"]
    FW --> GW["gateway (Nginx interno)"]

    subgraph Transacional ["Plano transacional - bank_net"]
        GW -->|"/"| Frontend["frontend"]
        GW -->|"/api/auth/*"| Auth["auth-service"]
        GW -->|"/api/accounts/*"| Accounts["accounts-api"]
        GW -->|"/api/payments/*"| Payments["payments-service"]
        GW -->|"/api/pix/*"| Accounts
        Payments -->|"debita conta (JWT repassado)"| Accounts
    end

    Load["load-generator (client_net interna)"] -->|"HTTP sintetico pela borda"| FW

    subgraph Dados ["Rede de dados - data_net interna"]
        DB[("PostgreSQL transacional")]
        PGExp["postgres-exporter (pg_monitor)"]
        PGExp -->|"SQL de leitura de estatísticas"| DB
    end
    Auth -->|"SQL"| DB
    Accounts -->|"SQL"| DB

    subgraph Observabilidade ["Plano de observabilidade - observability_net"]
        Prom["Prometheus"] -->|"alertas"| AM["Alertmanager"]
        NE["node-exporter"]
        CA["cAdvisor"]
        Loki["Loki - logs completos"]
        Alloy["Grafana Alloy"]
        Graf["Grafana"] -->|"consultas de métricas"| Prom
        Graf -->|"consultas de logs"| Loki
        Alloy -->|"logs de stdout/stderr"| Loki
        ZServer["Zabbix Server"]
        ZWeb["Zabbix Web :8080 interno"]
        ZDB[("MySQL exclusivo do Zabbix")]
        ZAgent["Zabbix Agent 2 - checks"]
        ZWeb --> ZServer
        ZServer --> ZDB
        ZAgent -->|"dados ativos / TCP 10051"| ZServer
        ZAgent -->|"LogQL: contagens agregadas"| Loki
    end

    Prom -.->|"scrape /metrics"| Auth
    Prom -.->|"scrape /metrics"| Accounts
    Prom -.->|"scrape /metrics"| Payments
    Prom -.->|"scrape /metrics"| Frontend
    Prom -.->|"scrape /metrics :9187"| PGExp
    Prom -.->|"scrape"| NE
    Prom -.->|"scrape"| CA
    ZAgent -.->|"HTTP health checks"| Frontend
    ZAgent -.->|"HTTP health checks"| Auth
    ZAgent -.->|"HTTP health checks"| Accounts
    ZAgent -.->|"HTTP health checks"| Payments
    ZAgent -.->|"HTTP health checks"| NE
    ZAgent -.->|"HTTP health checks"| CA
```

## Matriz de conexões do monitoramento

| Origem | Destino | Protocolo/porta | Finalidade e controle | Validação |
|---|---|---|---|---|
| Prometheus | frontend e APIs | HTTP :3000, `/metrics` | Scrape direto nas redes internas, sem passar pelo gateway público. | Configuração estática; o teste de rede verifica alvos `UP`. |
| Prometheus | postgres-exporter | HTTP :9187, `/metrics` | Coletar métricas PostgreSQL. O exporter não publica porta no host. | Configuração estática; o teste de rede verifica o endpoint e o alvo. |
| postgres-exporter | PostgreSQL (`db`) | PostgreSQL :5432, usuário `prometheus_exporter` | Consulta views estatísticas com role `pg_monitor`; não usa `bank_app` nem a senha administrativa. | Papel criado pelo SQL de bootstrap/migração; `pg_up=1` é validado pelo teste de rede. |
| Alloy | Docker Engine do host | Socket Unix `/var/run/docker.sock` | Descoberta dos containers e leitura de logs Docker; o mount `:ro` **não** limita quais operações da API Docker podem ser requisitadas. | Configuração estática e validação Alloy na CI. |
| Alloy | Loki | HTTP :3100, push de logs | Envia as linhas de stdout/stderr dos containers ao armazenamento de logs. | Configuração estática; readiness Alloy/Loki é testada no script de rede. |
| PostgreSQL (`db`) | Docker stdout/stderr → Alloy → Loki | Logs do container | Registra conexões, desconexões, esperas por locks, checkpoints e erros; não ativa log de todas as instruções SQL. | `log_connections`, `log_disconnections`, `log_lock_waits` e `log_checkpoints` são verificados pelo script de rede. |
| Grafana | Prometheus / Loki | HTTP :9090 / :3100 | Dashboards e investigação das métricas e linhas de log. | Configuração provisionada; verificação dinâmica no teste de rede. |
| Zabbix Agent 2 | frontend, APIs, gateways, node-exporter, cAdvisor e serviços de observabilidade | HTTP interno :3000 / :80 / :9100 / :8080 | Healthchecks em endpoints allowlisted; agente fica em `bank_net` e `observability_net`. | Os checks são criados pelo bootstrap; o teste de rede verifica as associações e os endpoints essenciais. |
| Zabbix Agent 2 | Loki | HTTP :3100, consulta LogQL | Lê contagens agregadas de seis categorias em uma janela móvel de cinco minutos; não copia linhas brutas para o Zabbix. | Itens e triggers provisionados pelo bootstrap; runtime é coberto pela stack CI. |
| Zabbix Agent 2 | Loki | HTTP :3100, consulta LogQL | Conta também o total de entradas de log nos últimos cinco minutos; zero entradas dispara alerta de possível quebra na ingestão. | O teste automatizado executa as consultas LogQL e exige que haja logs recentes no Loki. |
| Zabbix Agent 2 | Zabbix Server | TCP :10051, active checks | Envia resultados dos itens e heartbeat; não é necessária porta passiva publicada no host. | Host e itens provisionados pelo bootstrap. |
| Zabbix Web / Server | MySQL `zabbix-db` | MySQL :3306 | Banco exclusivo de configuração e histórico do Zabbix, separado do PostgreSQL transacional. | Healthcheck MySQL e teste de prontidão da interface. |
| Host local | Zabbix Web | HTTP `127.0.0.1:8082` → interno :8080 | Interface de administração; é a única porta do Zabbix publicada no host. | Bind declarado no Compose; o teste de rede aguarda a interface ficar pronta. |

O status de um endpoint de métricas pode ser HTTP 200 mesmo quando o banco por trás está indisponível. Por isso, além de testar o alvo `postgres`, o teste automatizado consulta `pg_up` e exige valor `1`. A presença da definição Compose, isoladamente, não comprova conectividade em uma instalação local não executada.

## Por que os serviços se conectam assim

- **Firewall HTTP como única entrada publicada**: limita métodos, tamanho do corpo, conexões e taxa por IP antes do gateway interno. O gateway retira os prefixos das APIs tradicionais; as rotas Pix preservam `/pix` dentro do accounts-api.
- **`payments-service` não duplica lógica de saldo**: um pagamento de boleto
  é, internamente, uma transferência para a conta de sistema `BILLERS-0`.
  O `payments-service` repassa o JWT do cliente sem alteração — quem
  valida e aplica a regra de saldo continua sendo o `accounts-api`. Isso
  evita ter duas fontes de verdade sobre saldo.
- **A conta de origem nunca vem do cliente**: tanto em `/transfers` quanto
  em `/balance/me`, a conta é sempre derivada do `customerId` dentro do JWT
  validado — nunca de um parâmetro que o cliente poderia manipular.
- **Prometheus** faz scrape direto dos endpoints `/metrics` e do `postgres-exporter`; não passa pelo gateway e não armazena logs brutos.
- **Alloy + Loki** mantêm o pipeline de logs: os serviços e proxies escrevem em stdout/stderr, Alloy coleta logs Docker e Loki preserva as linhas consultáveis.
- **Zabbix** monitora a disponibilidade dos componentes e consulta o Loki para produzir contagens agregadas de erros críticos, falhas de banco, HTTP 5xx, autenticação, falhas transacionais e sinais de segurança. Os valores enviados ao Zabbix são contagens, não linhas brutas dos logs. Os alertas do Prometheus e do Zabbix se complementam; não são dois sistemas de armazenamento de logs.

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
| POST | `/api/accounts/transfers` | accounts-api | JWT | Transferência atômica (`destIdentifier` = conta ou chave Pix) |
| GET | `/api/pix/keys` | accounts-api | JWT | Lista chaves Pix da própria conta |
| POST | `/api/pix/keys` | accounts-api | JWT | Cria chave CPF, e-mail verificado ou aleatória |
| DELETE | `/api/pix/keys/:id` | accounts-api | JWT | Exclui chave da própria conta |
| POST | `/api/pix/transfers` | accounts-api | JWT | Transfere por chave Pix no ledger existente e com idempotência |
| POST | `/api/payments/create` | payments-service | JWT | Pagamento (transferência para `BILLERS-0`) |
| GET | `/health`, `/metrics` | serviços internos | — | Health checks; métricas bloqueadas pela borda pública |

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
| `up{job=...}` de frontend/auth-service/accounts-api/payments-service | Disponibilidade dos canais digitais | Painel "Disponibilidade" (Prometheus `up`) |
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
centralizados, alertas básicos testáveis, tráfego sintético contínuo.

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
- **Login com Google** usa OAuth2 Authorization Code e `state` JWT curto vinculado a cookie `HttpOnly; SameSite=Lax`; o callback rejeita state ausente ou diferente do cookie. O ID token é verificado antes de confiar na identidade, e e-mail só pode virar chave Pix se `email_verified=true`.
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
- **Auto-scaler opcional** (`apps/autoscaler/`): ativado pelo perfil Compose `autoscaling`, consulta o Prometheus e usa `docker compose up --scale`. Fica desativado por padrão porque precisa do socket Docker, que concede controle privilegiado do host; escala apenas imagens já construídas.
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
for f in db/init/*.sql; do psql -d banco_aurora_test -f "$f"; done
cd apps/backend && pip install -r requirements-test.txt
DB_HOST=localhost DB_USER=bank_admin DB_PASSWORD=<sua_senha> DB_NAME=banco_aurora_test sh run-tests.sh
```

Os 54 testes de integração do backend antigo (22 `auth-service` + 7 OAuth + 25
`accounts-api`) foram portados 1:1; a matriz de equivalência e o estado de
validação desta migração estão em `docs/backend-python-migration.md`.
