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
# gere segredos aleatórios locais (não reutilize exemplos em ambientes reais)
sed -i "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 24)/" infra/.env
sed -i "s/^APP_DB_PASSWORD=.*/APP_DB_PASSWORD=$(openssl rand -hex 24)/" infra/.env
sed -i "s/^JWT_SECRET=.*/JWT_SECRET=$(openssl rand -hex 32)/" infra/.env
sed -i "s/^GRAFANA_ADMIN_PASSWORD=.*/GRAFANA_ADMIN_PASSWORD=$(openssl rand -hex 24)/" infra/.env

cd infra
docker compose up -d --build
docker compose ps        # confirme que todos os servicos estao "healthy"/"running"
```

Para parar tudo: `docker compose down` (ou `down -v` para também apagar os
volumes/dados).

Se o banco já existia antes desta atualização, aplique a nova migração uma vez
(a inicialização do Postgres não repete scripts em volumes já criados):

```bash
docker compose -f infra/docker-compose.yml exec -T db psql -U bank_admin -d banco_aurora < db/init/004_transaction_safety.sql
docker compose -f infra/docker-compose.yml exec -T db /docker-entrypoint-initdb.d/005_app_role.sh
```

A aplicação usa o usuário `bank_app`, com permissões restritas; `bank_admin`
fica reservado à administração e às migrações.

## URLs e acessos

| Serviço | URL | Credenciais |
|---|---|---|
| Portal (app do banco) | http://localhost:8080 | `cliente1`…`cliente5` / `teste123` |
| Grafana | http://localhost:3001 | valores definidos em `infra/.env` (`GRAFANA_ADMIN_USER`/`PASSWORD`) |
| Prometheus | http://localhost:9090 | — |
| Alertmanager | http://localhost:9093 | — |
| cAdvisor | http://localhost:8081 | — |
| Postgres (debug, ex.: DBeaver/psql) | `localhost:5433` | valores definidos em `infra/.env` |

Além dos titulares de teste, a tela de login tem **"Cadastre-se"** — cria uma
conta nova de verdade (nome, CPF opcional, usuário, senha), com saldo zero.
E tem **"Entrar com Google"**, que fica desativado até você configurar
`GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET`/`GOOGLE_CALLBACK_URL` no `.env` —
o passo a passo de como conseguir essas credenciais está comentado no
próprio `infra/.env.example`.

Assim que o ambiente sobe, o serviço `load-generator` já começa a gerar
login/transferência/pagamento sintéticos automaticamente — o dashboard no
Grafana deve começar a mostrar dados em poucos minutos, sem precisar de
nenhuma ação manual.

## Redundância e escalabilidade

`frontend`, `auth-service`, `accounts-api` e `payments-service` sobem com
múltiplas réplicas (`deploy.replicas` no compose) atrás de um load balancer
dinâmico de verdade (Nginx com resolução DNS do Docker a cada 10s — não um
upstream fixo). Um auto-scaler próprio (`apps/autoscaler/`) observa a taxa
de requisições no Prometheus e ajusta o número de réplicas automaticamente.
Detalhes e limitações conhecidas em `docs/architecture.md` e
`apps/autoscaler/README.md`.

Para produção real (ou quando o Container Cluster da Binario Cloud estiver
disponível), `k8s/` tem os manifests Kubernetes equivalentes — mesma ideia,
mecanismos nativos do cluster. Guia completo em
`docs/kubernetes-migration.md`.

## Estrutura do repositório

```
projeto-integrador/
├── infra/                  # docker-compose.yml + .env.example
├── apps/
│   ├── frontend/            # UNICO container de front-end
│   ├── backend/              # backend em Python (FastAPI): 3 servicos de API, cada um seu proprio container
│   │   ├── common/           # lib interna compartilhada (logs, metricas, erros, JWT, DB) e helpers de teste
│   │   ├── auth-service/
│   │   ├── accounts-api/
│   │   └── payments-service/
│   ├── gateway/              # config do Nginx (load balancer dinamico)
│   ├── autoscaler/           # auto-scaler real (le Prometheus, escala via Docker)
│   └── load-generator/
├── k8s/                     # manifests Kubernetes (evolucao documentada)
├── db/                      # schema + seed fictício do Postgres (4 migrations)
├── monitoring/              # Prometheus, regras de alerta, Alertmanager, Grafana
├── logging/                 # Loki + Promtail
├── security/                # regras de seguranca e backlog de testes ofensivos
├── docs/                    # arquitetura, incidente simulado, guia de K8s
└── evidence/                # evidencias tecnicas (inclui timeline real do incidente)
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
- [x] Cadastro de novos clientes (saldo zero, numeração de conta automática)
- [x] Login com Google (OAuth2, opcional — funciona sem, se não configurado)
- [x] Backend migrado de Node.js para Python/FastAPI, mantendo contratos, métricas e regras de negócio — decisões, diferenças e **estado da validação** em `docs/backend-python-migration.md`
- [x] Suíte de testes automatizados do backend (os 54 testes originais portados 1:1 + testes novos; unitários e de integração, incluindo concorrência/atomicidade, ausência de deadlock e CSRF do OAuth)
- [x] Incidente simulado com MTTD/MTTR reais (ver `docs/incidente-simulado.md`)

## O que ainda falta (Sprints 2 e 3)

Ver a seção final de `docs/architecture.md` — registro formal de riscos,
testes de vulnerabilidade documentados, KRIs adicionais, dashboard v0.2/v1.0
com as 5 visões obrigatórias completas, relatório técnico-executivo e
preparação da defesa em banca.

## Rodando os testes automatizados

O backend (Python) tem testes **unitários** (rápidos, sem banco: regras de
negócio, validação, JWT, formatos) e de **integração** (contra Postgres de
verdade, sem mocks de banco) — ver `docs/architecture.md#testes-automatizados`
e `apps/backend/README.md`. A forma mais simples sobe um Postgres efêmero
(dados em memória, sempre limpo) e roda tudo:

```bash
docker compose -f infra/docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from backend-tests
docker compose -f infra/docker-compose.test.yml down -v
```

Sem Docker (Python 3.12 e um Postgres de teste com **as 3** migrações aplicadas):

```bash
for f in db/init/*.sql; do psql -d banco_aurora_test -f "$f"; done

cd apps/backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-test.txt
DB_HOST=localhost DB_USER=bank_admin DB_PASSWORD=<senha> DB_NAME=banco_aurora_test sh run-tests.sh
```

Sem as variáveis `DB_*`, os testes de integração são **pulados** (os unitários
sempre rodam). **Nunca rode os testes contra o mesmo banco usado para
demonstração** — eles criam transferências de verdade.

## Solução de problemas

- **Algum serviço reinicia em loop**: `docker compose logs -f <servico>` —
  o `auth-service` e o `accounts-api` esperam o Postgres ficar saudável
  (até ~40s na primeira subida) antes de aceitar tráfego.
- **Grafana sem dados**: confira em Prometheus (`http://localhost:9090/targets`)
  se todos os alvos estão "UP". Se algum estiver "DOWN", o serviço
  correspondente provavelmente ainda está inicializando ou falhou no build.
- **Porta já em uso**: ajuste o mapeamento de portas em
  `infra/docker-compose.yml` (lado esquerdo do `:`) e reinicie.
