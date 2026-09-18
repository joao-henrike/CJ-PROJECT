# Banco Aurora — Painel de Governança em Cibersegurança (MVP)

MVP (Sprint 1 — "Construir") do Projeto Integrador IV — Cenário 1 (Banco).
Todos os dados são fictícios, gerados para fins acadêmicos. Ver
`docs/architecture.md` para o diagrama completo de conexões e
`security/README.md` para as regras de segurança do laboratório.

## Pré-requisitos

- Docker Engine + plugin Docker Compose v2 (`docker compose version`)
- Portas livres no host: `8080, 3001, 9090, 9093, 8081, 9100, 3100, 5433`

## Como rodar

```bash
git clone <seu-repositorio>
cd projeto-integrador

cp infra/.env.example infra/.env
# edite infra/.env e troque todos os valores de exemplo

cd infra
docker compose up -d --build
docker compose ps        # confirme que todos os servicos estao "healthy"/"running"
```

Para parar tudo: `docker compose down` (ou `down -v` para também apagar os
volumes/dados).

## URLs e acessos

| Serviço | URL | Credenciais |
|---|---|---|
| Portal (app do banco) | http://localhost:8080 | `cliente1`…`cliente5` / `teste123` |
| Grafana | http://localhost:3001 | valores definidos em `infra/.env` (`GRAFANA_ADMIN_USER`/`PASSWORD`) |
| Prometheus | http://localhost:9090 | — |
| Alertmanager | http://localhost:9093 | — |
| cAdvisor | http://localhost:8081 | — |
| Postgres (debug, ex.: DBeaver/psql) | `localhost:5433` | valores definidos em `infra/.env` |

Assim que o ambiente sobe, o serviço `load-generator` já começa a gerar
login/transferência/pagamento sintéticos automaticamente — o dashboard no
Grafana deve começar a mostrar dados em poucos minutos, sem precisar de
nenhuma ação manual.

## Estrutura do repositório

```
projeto-integrador/
├── infra/            # docker-compose.yml + .env.example
├── apps/             # codigo dos servicos simulados (gateway, portal, apis, load-generator)
├── db/               # schema + seed fictício do Postgres
├── monitoring/       # Prometheus, regras de alerta, Alertmanager, provisioning do Grafana
├── logging/          # Loki + Promtail
├── security/         # regras de seguranca do laboratorio e backlog de testes ofensivos
├── docs/             # arquitetura e diagrama de conexoes
└── evidence/         # evidencias tecnicas autorizadas (prints, exports) - a preencher pela equipe
```

## O que este MVP entrega (Sprint 1)

- [x] Ambiente funcional em Docker Compose (7 serviços de negócio + 7 de
      observabilidade, 2 redes segmentadas)
- [x] Dashboard v0.1 com KPIs iniciais do Cenário Banco (disponibilidade,
      % transferências com sucesso, tempo médio de resposta, logins
      malsucedidos, CPU/memória por contêiner, logs centralizados)
- [x] Alertas testáveis (indisponibilidade de serviço, taxa de erro alta em
      transferências, pico de login malsucedido, CPU alta)
- [x] Dados fictícios + tráfego sintético contínuo (para já nascer com
      tendência histórica no dashboard)
- [x] Documentação de arquitetura e regras de segurança
- [x] Chave Pix (CPF/e-mail) como alternativa ao número de conta
- [x] Suíte de testes automatizados (33 testes: auth-service + accounts-api, incluindo concorrência/atomicidade)

## O que ainda falta (Sprints 2 e 3)

Ver a seção final de `docs/architecture.md` — registro formal de riscos,
testes de vulnerabilidade documentados, KRIs adicionais, dashboard v0.2/v1.0
com as 5 visões obrigatórias completas, relatório técnico-executivo e
preparação da defesa em banca.

## Rodando os testes automatizados

`auth-service` e `accounts-api` têm suíte de testes de integração real
(contra Postgres, sem mocks) — ver `docs/architecture.md#testes-automatizados`
para o passo a passo completo. Resumo:

```bash
psql -c "CREATE DATABASE banco_aurora_test"
psql -d banco_aurora_test -f db/init/001_init.sql
psql -d banco_aurora_test -f db/init/002_pix_keys.sql

cd apps/accounts-api && npm install && \
  JWT_SECRET=x BILLERS_ACCOUNT_NUMBER=BILLERS-0 DB_HOST=localhost DB_USER=bank_admin DB_PASSWORD=<senha> DB_NAME=banco_aurora_test \
  npm test
```

**Nunca rode os testes contra o mesmo banco usado para demonstração** — eles
criam transferências de verdade.

## Solução de problemas

- **Algum serviço reinicia em loop**: `docker compose logs -f <servico>` —
  o `auth-service` e o `accounts-api` esperam o Postgres ficar saudável
  (até ~40s na primeira subida) antes de aceitar tráfego.
- **Grafana sem dados**: confira em Prometheus (`http://localhost:9090/targets`)
  se todos os alvos estão "UP". Se algum estiver "DOWN", o serviço
  correspondente provavelmente ainda está inicializando ou falhou no build.
- **Porta já em uso**: ajuste o mapeamento de portas em
  `infra/docker-compose.yml` (lado esquerdo do `:`) e reinicie.
