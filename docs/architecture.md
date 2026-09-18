# Arquitetura — Banco Aurora (MVP, Sprint 1)

## Visão geral

Este ambiente simula um banco fictício ("Banco Aurora") para o **Cenário 1 —
Banco** do Projeto Integrador IV. Ele é dividido em dois planos de rede
Docker, isolados entre si:

- **`bank_net`** (plano transacional): gateway, portal, auth-service,
  accounts-api, payments-service, load-generator, banco de dados.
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
        Load["load-generator"] -->|"trafego sintetico"| GW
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
    Promtail -.->|"docker.sock: logs de todos os containers"| GW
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
| POST | `/api/auth/login` | auth-service | — | Valida credenciais e emite JWT |
| GET | `/api/accounts/me` | accounts-api | JWT | Perfil do titular + dados da conta |
| GET | `/api/accounts/balance/me` | accounts-api | JWT | Saldo da conta do titular |
| GET | `/api/accounts/transactions` | accounts-api | JWT | Extrato paginado (`limit`, `offset`, `kind`) |
| GET | `/api/accounts/transactions/:id` | accounts-api | JWT | Comprovante de uma transação |
| GET | `/api/accounts/lookup/:conta` | accounts-api | JWT | Confirma destinatário antes de transferir |
| POST | `/api/accounts/transfers` | accounts-api | JWT | Transferência atômica (`destIdentifier` = nº da conta OU chave Pix) |
| POST | `/api/payments/create` | payments-service | JWT | Pagamento (transferência para `BILLERS-0`) |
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
centralizados, alertas básicos testáveis, tráfego sintético contínuo.

**Ainda não entregue (Sprint 2 — Analisar):**
baseline de comportamento normal, testes de vulnerabilidade reais, registro
formal de riscos com probabilidade/impacto, KRIs adicionais, dashboard v0.2.

**Ainda não entregue (Sprint 3 — Integrar e Comunicar):**
casos de uso de detecção documentados, conformidade/gaps de controle,
dashboard v1.0 com as 5 visões obrigatórias completas, relatório
técnico-executivo, defesa em banca.


## Testes automatizados

`auth-service` e `accounts-api` têm suíte de testes de integração real
(`node --test` + `supertest`, sem mocks — contra Postgres de verdade), em
`apps/<serviço>/test/`. Cobrem, entre outras coisas:

- autenticação (login válido/inválido, token ausente/forjado);
- transferência com sucesso, saldo insuficiente, conta/chave inexistente,
  auto-transferência, payload inválido;
- resolução de destino por número de conta **e** por chave Pix (CPF, e-mail);
- classificação correta de pagamento vs. transferência;
- **concorrência**: duas transferências simultâneas que juntas excederiam o
  saldo — exatamente uma deve suceder (valida o `SELECT ... FOR UPDATE`);
- extrato: filtro por tipo, paginação, e isolamento (cliente nunca vê
  transação alheia);
- comprovante: dono e contraparte acessam, terceiro recebe 404 (não 403).

Rodar (contra um banco de **teste dedicado**, nunca o usado para demonstração):

```bash
# uma vez, para preparar o banco de teste
createdb banco_aurora_test  # ou psql -c "CREATE DATABASE banco_aurora_test"
psql -d banco_aurora_test -f db/init/001_init.sql
psql -d banco_aurora_test -f db/init/002_pix_keys.sql

# em cada servico
cd apps/accounts-api && npm install
JWT_SECRET=qualquer_coisa BILLERS_ACCOUNT_NUMBER=BILLERS-0 \
  DB_HOST=localhost DB_PORT=5432 DB_USER=bank_admin DB_PASSWORD=<sua_senha> DB_NAME=banco_aurora_test \
  npm test
```

Estado nesta entrega: **33/33 testes passando** (8 auth-service + 25
accounts-api), validado em rodada limpa (banco recriado do zero antes de
rodar) para garantir que não há dependência de estado entre testes.
