# Arquitetura atual — CJ Bank (29/10/2026)

> **Documento histórico do modo base (29/10/2026), preservado para rastreabilidade.** A topologia **atual** com URL local `https://cjbank.com`, TLS-edge, porta 443, CA privada, scripts, evidências e validações está em [HTTPS local CJ Bank](../../HTTPS_LOCAL_CJBANK.md) e [arquitetura operacional atual](../../ARCHITECTURE_CURRENT.md). Os exemplos `http://localhost:8080` abaixo referem-se ao modo base **sem** overlays HTTPS.

## Atualização de borda (14/11/2026)

A implantação local observada acrescentou `tls-edge` com certificado SAN `cjbank.com` e CA confiada no Debian/Firefox, bind `127.0.0.1:443`, resolução em `/etc/hosts`, encaminhamento interno `firewall:8082` e ausência de publicação HTTP 8080/8090 com overlay HTTPS. Os health checks do frontend/Auth/Accounts/Payments retornaram HTTP 200 via `https://cjbank.com`. Isso não implica domínio registrado, acesso público, mTLS interno ou autenticação web E2E validada. O diagrama/texto antigo seguinte é referência histórica para o Compose base.

## Escopo e aviso

O CJ Bank é uma aplicação bancária fictícia para laboratório acadêmico e demonstração de arquitetura, segurança, redes e observabilidade. Clientes, contas, saldos, cartões, chaves Pix e pagamentos são dados de teste. Não existe integração com SPI/DICT do Banco Central, adquirentes, boletos reais ou movimentação de dinheiro. Este repositório não é um sistema bancário de produção.

Este documento descreve o estado versionado na branch `main` após a integração do trabalho validado em `TESTE2`, commit-base `9c98c6ad8d6e8c1d7290dcdcd26d89661c402129`. Consulte o README principal para a instalação passo a passo e os guias especializados para os procedimentos operacionais.

## Componentes

| Componente | Responsabilidade | Persistência |
|---|---|---|
| Firewall HTTP (Nginx) | Entrada HTTP, limites de método/corpo/conexões/taxa e bloqueio de rotas internas | — |
| Gateway e gateway-standby (Nginx) | Roteamento HTTP e resolução dinâmica de réplicas via DNS Docker | — |
| Frontend (Node.js/Express) | Páginas HTML/CSS/JS servidas na mesma origem | — |
| auth-service (FastAPI) | Cadastro, login local, Google OAuth opcional, emissão e revogação de sessão | MariaDB |
| accounts-api (FastAPI) | Conta, saldo, extrato, comprovantes, ledger, transferências, Pix, cartões e controles de segurança | MariaDB |
| payments-service (FastAPI) | Valida pagamento demonstrativo e delega a operação à Accounts API | Não conecta diretamente ao banco |
| MariaDB 11.4 | Banco transacional da aplicação: titulares, usuários, contas, ledger, chaves Pix, segurança e cartões demonstrativos | Volume `mariadb_data` |
| Prometheus / Grafana / Alertmanager | Coleta, visualização e encaminhamento de alertas | Volumes Prometheus/Grafana |
| cAdvisor / node-exporter | Métricas de containers e host | — |
| Alloy / Loki | Coleta e consulta local de logs dos containers | Volumes Loki/Alloy |
| Zabbix | Monitoramento específico do MariaDB via Agent 2 e template MySQL/MariaDB | PostgreSQL 16 separado para dados do Zabbix |
| Load generator | Produz tráfego HTTP sintético pela borda | — |
| Autoscaler (opcional) | Ajusta réplicas com base em RPS do Prometheus, usando Docker Engine do host | — |
| Mobile Expo (perfil opcional) | App React Native; cliente da API, com NFC NDEF demonstrativo | Usa as APIs existentes |

**Separação importante de bancos:** MariaDB 11.4 é o banco da aplicação. PostgreSQL 16 continua no Compose somente como banco de histórico/configuração do Zabbix; não armazena as contas transacionais do CJ Bank.

## Fluxo principal de requisições

```text
Navegador / App Expo
        |
        v
Firewall HTTP (Nginx)
  host :8080 (principal)
  host :8090 (standby manual)
        |
        v
Gateway Nginx interno
  |          |             |               |
  v          v             v               v
Frontend   Auth API     Accounts API    Payments API
                         ^                 |
                         |<----------------+
                         |
                    MariaDB 11.4

Prometheus -> aplicações, exporters e cAdvisor
Grafana -> Prometheus / Loki / Zabbix datasource
Alloy -> Loki
Zabbix Server -> Zabbix Agent 2 -> MariaDB (usuário de monitoramento)
Zabbix Server -> PostgreSQL dedicado ao Zabbix
```

O gateway encaminha `/api/auth/*` para auth-service, `/api/accounts/*` para accounts-api, `/api/pix/*` para accounts-api preservando o prefixo interno `/pix/*`, e `/api/payments/*` para payments-service. Caminhos não mapeados sob `/api/` retornam 404; não caem no frontend.

O payments-service encaminha a operação ao accounts-api e preserva JWT/cabeçalhos relevantes. A Accounts API continua sendo a única dona do saldo, das chaves Pix e do ledger. Auth-service e Accounts API usam o usuário MariaDB `bank_app`, não o superusuário `root`.

O gateway consulta o DNS embutido do Docker em `127.0.0.11` com validade de 10 segundos e usa `proxy_pass` dinâmico para descobrir endereços de réplicas. A configuração é validada pela CI e pelos testes de rede; isso não é, isoladamente, prova de alta disponibilidade ponta a ponta.

## Redes Docker e isolamento

Os seis segmentos estão declarados em `infra/docker-compose.yml` e são conferidos por `scripts/test-network.sh`.

| Rede | Sub-rede / gateway | `internal` | Participantes e finalidade |
|---|---|---:|---|
| `edge_net` | `172.30.10.0/24` / `172.30.10.1` | não | Firewall e gateways; entrada HTTP. |
| `client_net` | `172.30.20.0/24` / `172.30.20.1` | sim | Firewall e load-generator; cliente sintético não contorna o firewall. |
| `bank_net` | `172.30.30.0/24` / `172.30.30.1` | não | Gateways, frontend, APIs e serviços que precisam do plano de negócio. |
| `observability_net` | `172.30.40.0/24` / `172.30.40.1` | não | Prometheus, Alertmanager, exporters, Grafana, Loki, Alloy, Zabbix Web e autoscaler. |
| `data_net` | `172.30.50.0/24` / `172.30.50.1` | sim | MariaDB, auth-service, accounts-api e Zabbix Agent 2. |
| `zabbix_net` | `172.30.60.0/24` / `172.30.60.1` | sim | PostgreSQL do Zabbix, Zabbix Server/Web/Agent e bootstrap. |

Os endereços de containers são dinâmicos e devem ser descobertos por nomes de serviço via DNS Docker; os valores acima são CIDRs/gateways das bridges. Gateway e payments-service não participam de `data_net`. O Zabbix Server não participa de `data_net` e não consulta diretamente MariaDB; o Agent 2 faz a consulta com o usuário `zbx_monitor`.

## Réplicas e disponibilidade

A configuração Compose define duas réplicas-base para frontend, auth-service, accounts-api e payments-service. O gateway resolve dinamicamente os nomes de serviços para distribuir requisições. A segunda instância `gateway-standby` fica disponível pela porta local 8090 como alternativa **manual**.

O perfil Compose `autoscaling` é opcional. Ele consulta Prometheus e pode escalar os serviços configurados:
- accounts-api: mínimo 2, máximo 6;
- auth-service: mínimo 2, máximo 4;
- payments-service: mínimo 1, máximo 3;
- frontend: mínimo 2, máximo 4.

O autoscaler usa `/var/run/docker.sock`, que equivale a controle privilegiado do daemon/host. Ative-o somente quando necessário e após ler [apps/autoscaler/README.md](../../../apps/autoscaler/README.md). Ele escala imagens já construídas; não faz build.

**Limitações de disponibilidade:** MariaDB é uma instância única, sem replicação/failover automático. O gateway standby não é failover automático. Réplicas de aplicação e gateway dinâmico não tornam o banco redundante nem provam HA completo.

## Portas publicadas no host

As portas são locais por padrão. A única entrada principal da aplicação é o firewall.

| Serviço | Host | Destino interno / finalidade |
|---|---:|---|
| Firewall principal | `127.0.0.1:8080` | Nginx :80 → gateway principal |
| Firewall / gateway standby | `127.0.0.1:8090` | Nginx :8081 → gateway standby |
| Expo Metro | `127.0.0.1:8081` | Perfil mobile |
| Grafana | `127.0.0.1:3001` | UI :3000 |
| Prometheus | `127.0.0.1:9090` | UI/API :9090 |
| Alertmanager | `127.0.0.1:9093` | UI/API :9093 |
| cAdvisor | `127.0.0.1:18080` | Métricas :8080; evita colisão com Expo :8081 |
| node-exporter | `127.0.0.1:9100` | Métricas :9100 |
| Zabbix Web | `127.0.0.1:8082` | UI/API :8080 |
| Loki | `127.0.0.1:3100` | API :3100 |
| MariaDB (debug local) | `127.0.0.1:3307` | MariaDB :3306; APIs usam rede interna |

Frontend, APIs, gateways, Zabbix Server/Agent, Alloy e demais serviços internos não devem receber publicação direta de portas no host. Para acessar o app no celular, configure deliberadamente `API_BIND_ADDRESS`, `MOBILE_DEV_BIND_ADDRESS` e `EXPO_PUBLIC_API_URL` conforme [apps/mobile/README.md](../../../apps/mobile/README.md), restringindo o firewall do host à LAN.

## Contratos HTTP relevantes

As rotas protegidas exigem JWT. A borda pública é o firewall/gateway.

| Área | Método e rota externa | Responsabilidade |
|---|---|---|
| Auth | `GET /api/auth/health` | Health e configuração Google |
| Auth | `POST /api/auth/login`, `POST /api/auth/signup` | Login e cadastro local |
| Auth | `PUT /api/auth/password` | Troca autenticada de senha local |
| Auth | `GET /api/auth/google`, `GET /api/auth/google/callback` | Google OAuth opcional |
| Accounts | `GET /api/accounts/me`, `GET /api/accounts/balance/me` | Perfil e saldo autenticado |
| Accounts | `GET /api/accounts/transactions`, `GET /api/accounts/transactions/{id}` | Extrato e comprovante |
| Accounts | `GET /api/accounts/lookup/{identifier}` | Consulta mascarada de conta/chave Pix |
| Accounts | `POST /api/accounts/transfers` | Transferência no ledger |
| Pix | `GET/POST /api/pix/keys`, `DELETE /api/pix/keys/{id}` | Gerenciamento de chaves |
| Pix | `POST /api/pix/transfers` | Transferência pela chave no ledger comum |
| Payments | `POST /api/payments/create` | Pagamento fictício encaminhado a Accounts API |
| Segurança | `GET/PUT /api/accounts/security/settings` | Contato, preferências e estado de segurança |
| Segurança | `POST /api/accounts/security/phone/send-code`, `POST /api/accounts/security/phone/verify` | Verificação de telefone com provedor SMS |
| Segurança | `GET /api/accounts/security/mfa`, `POST /api/accounts/security/mfa/setup`, `POST /api/accounts/security/mfa/enable`, `DELETE /api/accounts/security/mfa` | Configuração de MFA TOTP |
| Sessões | `GET /api/accounts/security/sessions`, `DELETE /api/accounts/security/sessions/{session_id}` | Consulta e revogação de sessões |
| Sessões | `GET /api/accounts/security/access-history` | Histórico de acessos |
| Agendamentos | `POST/GET /api/accounts/scheduled-transfers`, `DELETE /api/accounts/scheduled-transfers/{id}` | Agendar/cancelar transferência interna |
| Cartões | `GET/POST /api/accounts/cards`, `POST /api/accounts/cards/{id}/status` | Cartões virtuais demonstrativos |
| NFC | `POST /api/accounts/cards/payments` | Pagamento NDEF fictício após confirmação |

O Pix é implementado dentro de accounts-api para compartilhar a mesma tabela de chaves e o ledger. Chaves CPF, e-mail verificado, telefone verificado ou aleatória seguem [docs/pix-api.md](../../aplicacao/pix.md). Quando habilitado, MFA TOTP é exigido por operações transacionais compatíveis; o código é enviado em `X-Transaction-TOTP` e o contador é persistido para impedir reutilização.

## Frontend e aplicativo móvel

O frontend tem oito telas HTML: login, cadastro, dashboard, conta, transferências, pagamentos, Pix e perfil. O CSS e o logo originais são preservados; os JavaScripts foram integrados aos contratos atuais. `scripts/test-frontend-integration.cjs` verifica hashes das páginas, CSS e logo, referências HTML/JS/CSS e contratos de backend.

O app móvel é um cliente React Native/Expo executado pelo perfil `mobile`. Inclui login/cadastro, saldo, extrato, cartões demonstrativos, transferências/Pix, pagamentos e leitura/gravação NFC NDEF. NFC nativo exige development build; Expo Go não inclui o módulo nativo. NFC aqui não é EMV/contactless e não se conecta a carteira ou adquirente.

## Banco de dados e inicialização

O schema da aplicação está concentrado em:
- `db/mariadb/001_schema.sql`: estrutura, índices, tabelas, sequência e dados seed;
- `db/mariadb/002_app_role.sh`: usuário de runtime `bank_app` com privilégios mínimos;
- `db/mariadb/003_zabbix_monitor.sh`: usuário `zbx_monitor` com permissões de monitoramento.

Em volume novo, o MariaDB executa os scripts de `db/mariadb` em `/docker-entrypoint-initdb.d`. Em volume existente, esses scripts não são repetidos automaticamente. Após backup, `bash scripts/migrate-db.sh` reaplica o schema e os scripts de usuários; a rotina cria objetos/linhas ausentes, mas `CREATE TABLE IF NOT EXISTS` não altera a definição de tabelas já existentes. Ela não apaga volumes e não importa dados PostgreSQL. Planeje mudanças incompatíveis como migração explícita e verificada.

O PostgreSQL do Compose é exclusivo do Zabbix. Não confunda o banco de histórico do Zabbix com o banco transacional do CJ Bank.

## Observabilidade

- **Prometheus:** coleta métricas das APIs/frontend, node-exporter e cAdvisor; targets em `http://127.0.0.1:9090/targets`.
- **Grafana:** dashboards e datasources Prometheus, Loki e Zabbix.
- **Alertmanager:** recebe alertas configurados pelo Prometheus; não há destino externo de notificação habilitado por padrão.
- **Alloy/Loki:** descoberta e consulta local de logs dos containers.
- **Zabbix:** Agent 2 com template MySQL/MariaDB e PostgreSQL próprio para histórico/configuração.
- **Autoscaler:** integração opcional descrita acima.

Manual operacional: [monitoring/README.md](../../../monitoring/README.md).

## Testes e validação

Com a stack principal no ar e `infra/.env` configurado, execute na raiz:

```bash
bash scripts/test-firewall.sh
bash scripts/test-network.sh
bash scripts/validate-e2e.sh
bash scripts/validate-extreme.sh
node scripts/test-frontend-integration.cjs
node --test apps/mobile/test/*.test.cjs
```

A suíte do backend usa MariaDB temporário:

```bash
docker compose -f infra/docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from backend-tests
docker compose -f infra/docker-compose.test.yml down -v
```

O `down -v` acima se aplica somente ao projeto de teste isolado e remove seus volumes temporários. Não use o banco de demonstração para testes que escrevem dados.

A CI em `.github/workflows/ci.yml` está configurada para validar Compose/Nginx/Alloy, backend com MariaDB temporário, sintaxe JavaScript/Shell/Python, testes mobile, preservação dos artefatos do frontend, builds/exports Expo, auditoria de dependências, YAML/Kubernetes, smoke tests de firewall/rede e imagens backend. Consulte Actions para o status real de cada commit.

## Limitações conhecidas

- Tudo é demonstrativo; não há dinheiro real, SPI/DICT, EMV, adquirente ou integração com boletos reais.
- O MariaDB transacional é uma instância única, sem replicação/failover automático.
- O gateway standby é manual e não configura HA automático.
- O firewall é HTTP e local por padrão; não exponha o laboratório à Internet sem TLS, regras de rede, domínio e revisão de segurança.
- O autoscaler usa Docker socket e requer avaliação de privilégio.
- A validação E2E HTTP não substitui automação de navegador, teste em dispositivo físico, teste de NFC em hardware, teste de carga/concor­rência ponta a ponta ou auditoria de segurança independente.
- Os manifests Kubernetes são ponto de partida e precisam de domínio, TLS, storage, NetworkPolicies e validação no cluster de destino.

## Referências operacionais

- [README principal](../../../README.md)
- [Backend Python](../../../apps/backend/README.md)
- [Frontend](../../../apps/frontend/README.md)
- [Mobile Expo/NFC](../../../apps/mobile/README.md)
- [Firewall HTTP](../../../apps/firewall/README.md)
- [Segurança](../../../security/README.md)
- [Observabilidade](../../../monitoring/README.md)
- [API Pix](../../aplicacao/pix.md)
- [Validação de 29/10/2026](../validacoes/2026-10-29.md)
