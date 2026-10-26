# Arquitetura — Banco Aurora

## Visão geral

Este ambiente simula um banco fictício ("Banco Aurora") para o **Cenário 1 —
Banco** do Projeto Integrador IV. O Docker Compose separa a comunicação em
cinco redes com funções diferentes:

- **`edge_net`**: proxy `edge-lb` de desenvolvimento, firewall escalável e gateways; só `edge-lb` publica portas no host.
- **`client_net`** (interna): o gerador de carga alcança o firewall, sem rota direta para o gateway.
- **`bank_net`**: gateways, frontend, APIs e coleta de métricas do plano transacional; não inclui PostgreSQL.
- **`data_net`** (interna): PostgreSQL, auth-service, accounts-api e `postgres-exporter`. O exporter usa a role restrita `prometheus_exporter`/`pg_monitor` para leitura de métricas; gateway, payments-service e Zabbix não acessam o banco diretamente.
- **`observability_net`**: Prometheus, Alertmanager, node-exporter, cAdvisor, `postgres-exporter`, Grafana, Loki, Alloy e Zabbix (server, interface web, banco próprio e Agent 2).

Os containers têm IPs atribuídos dinamicamente e se descobrem pelo DNS interno
do Docker (`127.0.0.11`). As sub-redes e os gateways das bridges são registrados
em `infra/docker-compose.yml` e verificados por `scripts/test-network.sh`.

Cada serviço declara limites de CPU e memória via deploy.resources.limits para
evitar que uma réplica sem limite esgote os recursos do PC. São limites máximos,
não reservas; observe docker stats durante carga e ajuste o perfil se houver
OOM/reinicializações. O driver de logs json-file roda com rotação de 10 MB por
arquivo e até três arquivos por container. Loki tem armazenamento próprio e
retenção configurada separadamente.

As conexões entre redes são intencionais: firewall entre `edge_net` e
`client_net`; gateways entre `edge_net` e `bank_net`; auth/accounts entre
`bank_net` e `data_net`; Prometheus e autoscaler entre `bank_net` e
`observability_net`; o Zabbix Agent 2 usa essas redes para checar endpoints internos e consultar o Loki, sem montar o socket Docker. O autoscaler e o Alloy mantêm acesso ao socket Docker por razões distintas, ambos com privilégio elevado. O autoscaler permanece opcional no perfil Compose `autoscaling`.

## Diagrama de conexões

```mermaid
flowchart TB
    Browser["Cliente (navegador)"] -->|"HTTP :8080 local"| EdgeLB["edge-lb local"]
    EdgeLB --> FW["firewall Nginx (2–4 réplicas locais)"]
    FW -->|balanceamento dinâmico; standby automático| GW["gateway Nginx (2–4 réplicas locais)"]

    subgraph Transacional ["Plano transacional - bank_net"]
        GW -->|"/ — least_conn"| Frontend["frontend (2–4 réplicas locais)"]
        GW -->|"/api/auth/* — least_conn"| Auth["auth-service (2–4 réplicas locais)"]
        GW -->|"/api/accounts/* — least_conn"| Accounts["accounts-api (2–6 réplicas locais)"]
        GW -->|"/api/payments/* — least_conn"| Payments["payments-service (2–4 réplicas locais)"]
        GW -->|"/api/pix/* — least_conn"| Accounts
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
| Prometheus | frontend e APIs | HTTP :3000, `/metrics` | DNS-SD dos IPs individuais de cada réplica, a cada 15 s, sem passar pelo gateway. | Teste exige pelo menos dois alvos `UP` por serviço. |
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
| Zabbix DB init (one-shot) | MySQL `zabbix-db` | MySQL :3306 | Inicializa schema e dados iniciais uma única vez antes do serviço contínuo. | Compose exige `service_completed_successfully` antes de iniciar Zabbix Server. |
| Zabbix Web / Server | MySQL `zabbix-db` | MySQL :3306 | Banco exclusivo de configuração e histórico do Zabbix, separado do PostgreSQL transacional. | Healthcheck MySQL, schema pronto e teste de prontidão da interface. |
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

Os quatro painéis sugeridos no documento do cenário ("Saúde dos canais
digitais", "Transações e comportamento anômalo", "Incidentes e fraude simulada",
"Riscos e controles prioritários") se relacionam com cinco visões obrigatórias
do manual: executiva, infraestrutura/desempenho, segurança/incidentes,
vulnerabilidades/riscos e governança/conformidade.

O dashboard `overview.json` apresenta a visão operacional inicial. O dashboard
`governance.json` mapeia as cinco visões com métricas Prometheus/Loki para
desempenho e incidentes e painéis textuais para risco/controles. O registro de
riscos e o plano de testes são links estáticos, e os resultados Trivy/npm audit
são artefatos da CI — **não** são métricas dinâmicas do Grafana. A existência
dos painéis não certifica conformidade nem substitui a revisão humana dos riscos.
Para considerar a entrega validada, consulte o dashboard e o último run verde
da CI, inclusive os artefatos de dependências/imagens.

## O que é MVP (Sprint 1) vs próximos passos

**Entregue neste MVP (Sprint 1 — Construir):**
ambiente funcional completo, dashboard v0.1 com KPIs iniciais, logs
centralizados, alertas básicos testáveis, tráfego sintético contínuo.

**Entregue nesta rodada (parte do Sprint 2 — Analisar):**
cenário de incidente simulado e executado (indisponibilidade do
accounts-api, MTTD/MTTR reais medidos via Prometheus — ver
`docs/incidente-simulado.md`), com achados já convertidos em recomendações
de risco.

**Implementado nesta rodada (parte dos Sprints 2 e 3):**
registro inicial de riscos com probabilidade/impacto e ações pendentes;
plano reexecutável de testes; dashboard `governance.json` com as cinco visões
estruturadas; regras de alerta de réplica degradada; teste automatizado para
incidente 2 (perda e recuperação de uma réplica), com MTTD/MTTR impressos pela
execução real; testes de backup/restore, balanceamento e autoscaling na CI;
artefatos de npm audit e Trivy previstos para revisão.

**Ainda requer evidência/fechamento:**
baseline quantitativa em período representativo, triagem humana das descobertas
dos scanners, resultados medidos do incidente 2 em um run verde, notificação
externa (se exigida), painel de risco atualizado automaticamente e validação
final das consultas do dashboard em Grafana rodando. Uma implementação de teste
não deve ser descrita como teste aprovado antes de haver resultado verde.

**Sprint 3 — Integrar e Comunicar:**
relatório técnico-executivo e roteiro de defesa estão nos documentos do projeto;
a defesa em banca depende da apresentação humana e das evidências finais da CI.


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
  continuam funcionando normalmente. Google OAuth é uma integração externa
  opcional; para a demonstração exclusivamente local, mantenha as variáveis de
  OAuth vazias.

## Escalabilidade, balanceamento e disponibilidade

### Plano de aplicação — Docker Compose

- firewall, gateway, frontend, auth-service, accounts-api e payments-service
  começam com duas réplicas. O firewall deixa de publicar portas; `edge-lb`
  mantém a entrada local em loopback e distribui para o pool de firewall.
  O gateway usa upstreams Nginx com least_conn, zone e DNS dinâmico do Docker.
- O firewall atualiza o DNS interno a cada 10 s e distribui tráfego entre
  gateways primários; gateway-standby é backend de backup quando todas as
  instâncias primárias falham. A porta 8090 permanece como caminho manual de
  diagnóstico; a porta 8080 continua a entrada normal.
- Prometheus usa dns_sd_configs para descobrir IPs individuais das réplicas
  a cada 15 s; dashboards e autoscaler usam métricas agregadas de todas elas.
- apps/autoscaler calcula RPS por réplica, exige targets Prometheus saudáveis,
  sobe após duas janelas de carga alta e reduz após cinco janelas de baixa.
  Escala uma réplica por vez e respeita cooldown de 120 s para evitar oscilações.
- O auto-scaler é opcional (--profile autoscaling): montar o socket Docker
  concede acesso privilegiado ao host. Ele não constrói imagens; faça build
  inicial antes de habilitar escala automática.

### Escalabilidade local e demonstração

A topologia executável nesta entrega é Docker Compose em um único PC. O
balanceador local `edge-lb`, o firewall e o gateway distribuem tráfego entre
réplicas de containers; Prometheus descobre as réplicas por DNS-SD e o autoscaler
opcional usa RPS para aplicações e CPU/cAdvisor para firewall e gateway.

Nenhum módulo de provisionamento cloud ou infraestrutura AWS faz parte da
implementação atual. Uma possível adaptação para AWS pertence a uma fase futura
separada e não altera os passos necessários para executar esta demonstração.

### Alternativa futura: Kubernetes local (fora do runtime atual)

Service distribui conexões entre Pods prontos e Ingress roteia tráfego externo.
Deployments usam HPA baseado em CPU, scale-up controlado, estabilização de cinco
minutos para scale-down, topologySpreadConstraints e PodDisruptionBudget para
reduzir risco de evicções voluntárias. HPA exige metrics-server; escala por RPS
exigiria Prometheus Adapter, não incluso aqui.

### Limites de disponibilidade local

- Compose executa em um único host. Réplicas de firewall, gateway e aplicações
  recuperam falhas de processo, mas `edge-lb`, daemon Docker e o próprio PC são
  pontos únicos de falha. Isto é uma limitação declarada da demonstração local,
  não uma promessa de alta disponibilidade entre máquinas.
- PostgreSQL transacional, MySQL do Zabbix, Prometheus, Grafana e Loki mantêm
  estado e não entram no autoscaler; os bancos do laboratório são instâncias
  únicas, sem replicação nem failover automático.
- O gateway standby é uma rota de diagnóstico alternativa; não substitui uma
  estratégia de alta disponibilidade do host ou do banco.
- Para demonstrar tolerância à falha de uma máquina seriam necessários outros
  hosts e uma arquitetura de dados/entrada adequada, o que não integra esta fase.
- Nenhuma configuração garante perfeição sozinha. Teste carga, falha de réplica,
  backup e restauração dentro do ambiente de demonstração.

**Validação:** CI valida sintaxe Nginx/YAML/manifests; teste de rede confirma
mínimo de réplicas e dois targets Prometheus saudáveis por serviço. Isso não
equivale a um teste de failover em produção nem cobre perda total do host.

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
