# Referência técnica atual — CJ BANK / Banco Aurora

Esta página consolida o estado da branch JoaoH. Use os READMEs especializados para detalhes operacionais. A branch main pode divergir; confira sempre o commit e a execução de CI antes de declarar uma versão aprovada.

> **Projeto acadêmico, ledger fictício.** Não há integração com SPI/DICT do Banco Central, bancos, boletos ou trilhos reais de pagamento. Clientes, contas, chaves, saldos e pagamentos são sintéticos.

## 1. Inventário atual

| Área | Implementação | Estado/limite |
|---|---|---|
| Frontend | Node.js 24 + Express; HTML/CSS/JS em apps/frontend/public | Usado pelo Compose; oito telas originais protegidas por hash na CI |
| Auth | FastAPI, bcrypt, JWT HS256, cadastro local, Google OAuth opcional | OAuth exige credenciais externas |
| Accounts API | FastAPI, PostgreSQL, saldos, extratos, comprovantes, transferências, Pix, segurança, agendamentos | Único dono do ledger |
| Payments API | FastAPI que encaminha ao accounts-api | Pagamento fictício, sem integração externa |
| Banco | PostgreSQL 16, SQL explícito, usuário runtime bank_app | Instância única, sem HA/failover |
| Entrada | Nginx firewall + gateway; gateway standby manual | Métodos/rate limits/rotas sensíveis filtrados |
| Observabilidade | Prometheus, Grafana, Alertmanager, cAdvisor, node-exporter | Alertmanager sem receiver externo |
| Logs | Alloy → Loki → Grafana | Depende dos containers e acesso do Alloy ao Docker socket |
| PostgreSQL monitorado | Zabbix Server/Agent 2, template PostgreSQL, datasource Grafana | Sem dashboard Zabbix dedicado |
| Autoescalonamento | Node.js consulta Prometheus e ajusta réplicas Compose | Perfil opt-in; socket Docker privilegiado |
| Kubernetes | Manifests em k8s/ | Base de migração, não cluster validado |

apps/frontend é o frontend real do Compose. apps/portal também existe, mas não é referenciado pelo Compose principal. As oito telas são login, cadastro, dashboard, conta, transferências, pagamentos, Pix e perfil. A UI Pix faz transferência; gerenciamento completo de chaves é API backend-only.

## 2. Arquitetura, redes e portas

~~~text
Browser -> Firewall Nginx :8080 -> Gateway Nginx -> frontend / auth-service / accounts-api / payments-service
auth-service ---------------------\
accounts-api ---------------------+-> PostgreSQL db:5432
payments-service -> accounts-api --/

Prometheus <- métricas das APIs/frontend + node-exporter/cAdvisor
Prometheus -> regras -> Alertmanager
Docker logs -> Alloy -> Loki <- Grafana
PostgreSQL da aplicação <- Zabbix Agent 2 -> Zabbix Server -> PostgreSQL próprio
~~~

O gateway resolve nomes via DNS do Docker e atualiza a resolução para localizar réplicas. O gateway standby é manual, não failover automático. Payments-service não mantém ledger nem grava SQL: encaminha ao accounts-api, que registra para a conta fictícia BILLERS-0.

| Serviço | Host/local | Finalidade |
|---|---|---|
| Firewall + gateway principal | 127.0.0.1:8080 | Entrada principal |
| Firewall + gateway standby | 127.0.0.1:8090 | Teste manual alternativo |
| Grafana | http://127.0.0.1:3001 | Dashboards |
| Prometheus | http://127.0.0.1:9090 | Métricas/targets |
| Alertmanager | http://127.0.0.1:9093 | Alertas |
| cAdvisor | http://127.0.0.1:8081 | Métricas de containers |
| node-exporter | http://127.0.0.1:9100 | Métricas do host |
| Zabbix Web | http://127.0.0.1:8082 | Monitoramento PostgreSQL |
| Loki | http://127.0.0.1:3100 | API de logs |
| PostgreSQL | 127.0.0.1:5433 | Porta local de depuração; internamente 5432 |
| Alloy | sem porta publicada | Interface interna 12345 |
| Frontend/APIs/gateways | sem porta própria no host | Redes Docker |

| Rede | CIDR | Função |
|---|---|---|
| edge_net | 172.30.10.0/24 | Firewall e gateways |
| client_net | 172.30.20.0/24 | Interna; gerador alcança firewall, não gateway |
| bank_net | 172.30.30.0/24 | Gateway, frontend e APIs |
| observability_net | 172.30.40.0/24 | Métricas, logs e UIs |
| data_net | 172.30.50.0/24 | Interna; PostgreSQL e serviços que precisam de SQL |
| zabbix_net | 172.30.60.0/24 | Interna; banco/control plane Zabbix |

Volumes persistentes: db_data, prometheus_data, grafana_data, loki_data, alloy_data e zabbix_db_data. Compose down preserva volumes; down -v apaga volumes do projeto selecionado.

## 3. Funcionalidades

### Auth e perfil
- Login local com bcrypt, cadastro e JWT HS256.
- Google OAuth é opcional; sem GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET e GOOGLE_CALLBACK_URL, login local funciona e OAuth responde 501 controlado.
- Troca de senha local; contas Google não têm senha local.
- Perfil, sessões revogáveis e histórico de acesso são persistidos.
- Apagar o token de sessionStorage não revoga sessão no servidor; trocar senha não revoga automaticamente todas as sessões já emitidas.

### Transferências, pagamentos e Pix
- Titular/origem derivam do JWT; extrato é paginado e comprovantes são limitados aos participantes.
- Valores são inteiros em centavos. Transferências usam transações SQL, locks ordenados e Idempotency-Key; payload diferente com a mesma chave gera conflito.
- Pagamentos são fictícios e encaminhados a BILLERS-0; não há integração com banco/boletos reais.
- Pix suporta CPF normalizado, e-mail Google verificado, chave aleatória gerada no servidor e telefone E.164 verificado. Não consulta SPI/DICT nem liquida dinheiro real.
- A UI cobre transferência Pix; gerenciamento de chaves é API autenticada backend-only.

### MFA, telefone, agendamentos e preferências
- MFA TOTP opcional para confirmação transacional; operações suportadas recebem X-Transaction-TOTP.
- TOTP é cifrado. MFA_ENCRYPTION_KEY é opcional, mas recomendada, estável e independente de JWT_SECRET. Sem ela, a cifra deriva de JWT_SECRET.
- Agendamento reserva saldo em blocked_balance_cents; worker accounts-api verifica vencimentos a cada ~5s e marca executed/failed/cancelled. Data ISO-8601 com fuso, de 30 segundos a 365 dias no futuro.
- SMS_PROVIDER_URL/TOKEN habilitam códigos de verificação telefônica; sem provedor, envio retorna 503. Desafio expira em 5 minutos e tem limites de tentativas/envio.
- Flags emailNotifications, smsNotifications, loginAlerts e transferAlerts são persistidas; envio automático desses alertas não está implementado.

## 4. Matriz de rotas

Todas as rotas de conta exigem JWT, salvo saúde/login/cadastro/OAuth.

| Rota pública | Método | Função |
|---|---|---|
| /api/auth/health | GET | Health + banco |
| /api/auth/login, /api/auth/signup | POST | Login/cadastro |
| /api/auth/google, /api/auth/google/callback | GET | OAuth opcional |
| /api/auth/password | PUT | Troca de senha |
| /api/accounts/health | GET | Health + PostgreSQL |
| /api/accounts/me, /api/accounts/balance/me | GET | Perfil/saldo |
| /api/accounts/transactions | GET | Extrato paginado/filtrado |
| /api/accounts/transactions/{id} | GET | Comprovante |
| /api/accounts/lookup/{identifier} | GET | Consulta de destinatário |
| /api/accounts/transfers | POST | Transferência imediata |
| /api/accounts/security/settings | GET/PUT | Contato, preferências, saldos |
| /api/accounts/security/phone/send-code, /verify | POST | Verificação telefônica |
| /api/accounts/security/mfa | GET/DELETE | Estado/desabilitação MFA |
| /api/accounts/security/mfa/setup, /enable | POST | Configuração/habilitação MFA |
| /api/accounts/security/sessions | GET | Lista sessões |
| /api/accounts/security/sessions/{session_id} | DELETE | Revoga sessão |
| /api/accounts/security/access-history | GET | Histórico de acesso |
| /api/accounts/scheduled-transfers | GET/POST | Lista/cria agendamento |
| /api/accounts/scheduled-transfers/{transfer_id} | DELETE | Cancela pendência |
| /api/pix/keys | GET/POST | Lista/cria chave CPF/email/random/phone |
| /api/pix/keys/{key_id} | DELETE | Remove chave do titular |
| /api/pix/transfers | POST | Transferência Pix simulada |
| /api/payments/health | GET | Health payments-service |
| /api/payments/create | POST | Pagamento simulado |

A interface também usa /api/accounts/pix/* como alias; o gateway encaminha para handlers /pix/*. /api desconhecida retorna 404; métricas, OpenAPI docs e arquivos sensíveis não são públicos.

## 5. Variáveis e banco

| Variáveis | Uso |
|---|---|
| POSTGRES_USER/PASSWORD/DB | Admin inicial e banco transacional |
| DB_APP_PASSWORD | Senha bank_app, diferente da senha admin |
| JWT_SECRET | JWT HS256, segredo aleatório de pelo menos 32 caracteres |
| GRAFANA_ADMIN_USER/PASSWORD | Acesso administrativo Grafana |
| ZABBIX_DB_PASSWORD | Banco próprio Zabbix |
| ZABBIX_ADMIN_PASSWORD | Conta admin Zabbix |
| ZABBIX_GRAFANA_PASSWORD | Conta grafana_reader |
| ZABBIX_PG_MONITOR_PASSWORD | Papel zbx_monitor |
| GOOGLE_CLIENT_ID/SECRET/CALLBACK_URL | OAuth Google opcional, em conjunto |
| PORTAL_BASE_URL | Redirect OAuth |
| MFA_ENCRYPTION_KEY | Opcional; chave estável separada para TOTP |
| SMS_PROVIDER_URL/TOKEN | Endpoint/token para SMS de verificação |

Gere valores distintos com openssl rand -hex 32. Não versione infra/.env. Alterar senha no .env não altera a senha armazenada num volume PostgreSQL já inicializado.

| SQL | Finalidade |
|---|---|
| 000_app_role.sql | Papel runtime |
| 001_init.sql | Schema/seed fictício |
| 002_pix_keys.sql | Tabela Pix |
| 003_signup_oauth.sql | Cadastro/OAuth/e-mail |
| 004_idempotency_and_cpf.sql | CPF canônico, unicidade, idempotência e beneficiário |
| 005_extended_banking.sql | Contato, telefone, saldo bloqueado, preferências, MFA, sessões, eventos, SMS e agendamentos |

Scripts de init rodam automaticamente só em volume vazio. Para volume existente, faça backup e use scripts/migrate-db.sh; não apague db_data como primeira resposta a erro.

## 6. Monitoramento e métricas

Prometheus jobs: prometheus, node-exporter, cadvisor, frontend, auth-service, accounts-api, payments-service. Métricas incluem bank_http_requests_total, bank_http_request_duration_seconds, bank_login_attempts_total, bank_signups_total, bank_transfers_total e bank_payments_total conforme os eventos ocorram.

Alertas: ServicoIndisponivel, TaxaDeErroAltaTransferencias, PicoDeAutenticacoesMalsucedidas e ContainerAltoUsoCPU. Alertmanager não tem receiver externo. Grafana provisiona Banco Aurora — Visão Geral (v0.1), datasources Prometheus/Loki/Zabbix; dashboard geral usa Prometheus/Loki, sem dashboard Zabbix dedicado. Zabbix monitora PostgreSQL pelo template oficial PostgreSQL by Zabbix agent 2. Não existe exporter Prometheus dedicado do Nginx.

## 7. Segurança e limitações abertas

- Firewall aceita GET, HEAD, POST, PUT, DELETE e OPTIONS; TRACE, PATCH, CONNECT e demais métodos retornam 405.
- Corpo até 100 KiB; auth 5 req/s/IP burst 10; outras APIs 30 req/s/IP burst 60; 40 conexões simultâneas/IP.
- Backend não tem rate limit distribuído por identidade; a borda limita por IP.
- **Risco MFA:** /security/mfa/enable pode substituir segredo TOTP ativo sem fator antigo/forte reautenticação. Corrigir antes de qualquer uso real.
- Trocar senha não revoga todas as sessões automaticamente.
- Flags de alertas são armazenadas sem envio automático.
- JWT HS256 usa segredo compartilhado. HTTP local sem TLS. PostgreSQL sem HA; gateway standby manual.
- Autoscaler monta Docker socket privilegiado e permanece opt-in.
- Sem pentest, análise abrangente de dependências, browser E2E completo ou certificação.
- Kubernetes é base de migração: precisa TLS, secrets, NetworkPolicies, storage e validação no cluster.

## 8. Instalação por ZIP ou clone

Host: Docker Engine, Docker Compose v2, curl e OpenSSL. Node roda no container frontend; não é requisito para host subir a stack nem para validar JS.

~~~bash
cp -n infra/.env.example infra/.env
chmod 600 infra/.env
# Preencha os segredos obrigatórios com valores únicos, p.ex. openssl rand -hex 32.

sudo docker compose -p cj-project-joaoh-local \
  --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose -p cj-project-joaoh-local \
  --env-file infra/.env -f infra/docker-compose.yml up -d --build
sudo docker compose -p cj-project-joaoh-local \
  --env-file infra/.env -f infra/docker-compose.yml ps
~~~

URLs: app :8080, Grafana :3001, Prometheus :9090, Zabbix :8082. Seeds cliente1–cliente5 / teste123 são só para laboratório. Compose down preserva dados; down -v apaga volumes do projeto.

## 9. Testes e CI

~~~bash
bash scripts/test-firewall.sh
bash scripts/test-network.sh
bash scripts/validate-extreme.sh
~~~

O validador cobre Compose, arquivos/segredos, Bash/Python/JavaScript, estado/health, portas/mounts, PostgreSQL, redes, endpoints, Prometheus, Grafana/datasources, Loki/log lines, Zabbix, backend em PostgreSQL temporário e builds. JavaScript roda em container Node, sem instalar Node no host. Em ZIP sem .git, verificações Git-only são ignoradas; runtime/código continuam verificados.

A suíte backend usa infra/docker-compose.test.yml com PostgreSQL efêmero. O down -v da suíte deve ser limitado ao projeto temporário, nunca ao banco de demonstração. CI em .github/workflows/ci.yml roda em push/PR para main e JoaoH; confira Actions para o commit atual.

## 10. Documentação especializada

- README.md — entrada principal.
- docs/architecture.md — arquitetura e redes.
- apps/frontend/README.md — telas e contratos UI.
- apps/backend/README.md — APIs, banco e testes.
- docs/pix-api.md — API Pix.
- security/README.md — controles e riscos.
- monitoring/README.md e monitoring/zabbix/README.md — observabilidade.
- apps/autoscaler/README.md — autoscaling.
- docs/kubernetes-migration.md — migração Kubernetes.
- docs/backend-python-migration.md — registro histórico.
- docs/incidente-simulado.md — incidentes simulados.
- infra/docker-compose.yml / infra/docker-compose.test.yml — runtime/testes.
- .github/workflows/ci.yml — pipeline.