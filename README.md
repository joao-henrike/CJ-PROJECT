# Banco Aurora — Plataforma de demonstração de banco e governança em cibersegurança

Projeto acadêmico de um banco fictício, executado em Docker Compose, com frontend, APIs Python/FastAPI, PostgreSQL, proxy reverso, firewall HTTP, monitoramento, logs centralizados e um autoscaler opcional.

> **Aviso:** todos os clientes, saldos, chaves e pagamentos são dados de laboratório. O Pix é simulado no ledger local: não existe integração com SPI/DICT do Banco Central e nenhuma movimentação real de dinheiro. Não use este repositório como sistema bancário de produção.

## Índice

- [Visão geral](#visão-geral)
- [Arquitetura e fluxo de requisições](#arquitetura-e-fluxo-de-requisições)
- [Redes internas e comunicação entre containers](#redes-internas-e-comunicação-entre-containers)
- [Serviços e portas](#serviços-e-portas)
- [Rotas do firewall e do API Gateway](#rotas-do-firewall-e-do-api-gateway)
- [Funcionalidades do banco fictício](#funcionalidades-do-banco-fictício)
- [Instalação e primeiro start](#instalação-e-primeiro-start)
- [Configuração de variáveis e Google OAuth](#configuração-de-variáveis-e-google-oauth)
- [Banco de dados e migrações](#banco-de-dados-e-migrações)
- [Observabilidade](#observabilidade)
- [Zabbix: monitoramento do PostgreSQL](#zabbix-monitoramento-do-postgresql)
- [Testes e CI](#testes-e-ci)
- [Operação e diagnóstico](#operação-e-diagnóstico)
- [Segurança: controles e limites](#segurança-controles-e-limites)
- [Kubernetes](#kubernetes)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Limitações e próximos passos](#limitações-e-próximos-passos)

## Visão geral

O projeto divide responsabilidades em serviços pequenos e com contratos HTTP explícitos:

- **Frontend:** interface web servida pelo Node.js/Express. Não contém a lógica financeira.
- **Auth service:** login local, cadastro, OAuth do Google e emissão de JWT.
- **Accounts API:** saldos, perfil, extrato, transferências, consulta de destinatário e gerenciamento de chaves Pix. É a única dona do ledger de transações e da tabela de chaves.
- **Payments service:** valida um pagamento e o encaminha à Accounts API, que aplica as regras e registra a movimentação no ledger.
- **Firewall HTTP:** filtro Nginx na borda; única entrada HTTP publicada para a aplicação.
- **API Gateway:** Nginx interno que roteia caminhos, resolve nomes via DNS do Docker e distribui tráfego entre réplicas.
- **PostgreSQL:** persistência das contas, usuários, chaves e transações fictícias.
- **Observabilidade:** Prometheus, Grafana, Alertmanager, cAdvisor, node-exporter, Loki e Alloy; Zabbix complementa as métricas nativas do PostgreSQL.
- **Load generator:** cria tráfego sintético para demonstrar métricas e dashboards.
- **Autoscaler opcional:** lê métricas do Prometheus e ajusta o número de réplicas pelo Docker Engine.

## Arquitetura e fluxo de requisições

O caminho normal do navegador é:

~~~text
Navegador
   |
   | http://localhost:8080
   v
Firewall HTTP (Nginx)
   |
   v
API Gateway (Nginx)
   |--------------------|--------------------|--------------------|
   v                    v                    v                    v
Frontend            Auth service        Accounts API        Payments service
                       |                    ^                    |
                       |                    |                    |
                       +--------------------+                    |
                                            <--------------------+
                              PostgreSQL (db)
~~~

O gateway encaminha caminhos conhecidos para a API responsável. A API de pagamentos chama a Accounts API pela rede interna; ela não mantém um segundo ledger. As APIs de autenticação e contas conectam-se ao PostgreSQL usando o usuário de runtime de privilégio reduzido, chamado bank_app.

As duas instâncias do gateway usam a mesma configuração. A porta 8080 do firewall encaminha para o gateway principal; a porta 8090 encaminha para o gateway standby. A segunda porta é uma alternativa manual para testes, **não é failover automático**.

O Nginx do gateway consulta o DNS embutido do Docker (127.0.0.11) com validade de 10 segundos e usa proxy_pass com variável para evitar congelar a lista de IPs de réplicas no início. Isso permite descobrir réplicas quando o DNS do Docker as anuncia. A CI valida a sintaxe Nginx e também testa as rotas públicas e a conectividade por rede.

## Redes internas e comunicação entre containers

A aplicação usa seis redes Docker com propósitos diferentes. Um container só resolve os nomes dos serviços conectados à(s) mesma(s) rede(s); isso é intencional — não queremos acesso irrestrito de todos os containers a todos os outros.

| Rede | Sub-rede IPv4 | Gateway da bridge | Tipo e participantes principais |
|---|---|---|---|
| `edge_net` | `172.30.10.0/24` | `172.30.10.1` | `bridge`: firewall, gateway e gateway-standby; entrada HTTP isolada. |
| `client_net` | `172.30.20.0/24` | `172.30.20.1` | `bridge` com `internal: true`: firewall e load-generator; sem saída direta para outras redes/Internet. |
| `bank_net` | `172.30.30.0/24` | `172.30.30.1` | `bridge`: gateways, frontend, APIs, Prometheus e autoscaler; não inclui PostgreSQL. |
| `observability_net` | `172.30.40.0/24` | `172.30.40.1` | `bridge`: Prometheus, Alertmanager, exporters, Grafana, Loki, Alloy e autoscaler. |
| `data_net` | `172.30.50.0/24` | `172.30.50.1` | `bridge` com `internal: true`: PostgreSQL, auth-service, accounts-api e agente Zabbix de leitura. |
| `zabbix_net` | `172.30.60.0/24` | `172.30.60.1` | `bridge` com `internal: true`: banco próprio do Zabbix, server, web, agente e bootstrap. A interface web também participa de `observability_net`. |

**DNS e atribuição de IP:** o Docker Embedded DNS atende em `127.0.0.11` dentro dos containers conectados às redes. Os serviços são encontrados por nomes estáveis do Compose — por exemplo, `gateway`, `accounts-api`, `payments-service` e `db` — e não por IP individual. Os IPs dos containers são atribuídos dinamicamente dentro dos CIDRs registrados; isso permite escalar réplicas sem endereços fixos conflitantes. O Nginx do API Gateway já consulta `127.0.0.11` com validade de 10 segundos. Os gateways listados acima são os gateways IP das bridges Docker, não o serviço Nginx chamado API Gateway.

**Isolamento do banco:** PostgreSQL não compartilha `bank_net` com o gateway e o serviço de pagamentos; fica em `data_net`, uma rede interna. `auth-service` e `accounts-api` acessam o banco para operações de negócio. O `zabbix-agent2` participa de `data_net` somente para entregar métricas, usando o papel `zbx_monitor` com privilégio `pg_monitor`. O banco de histórico do Zabbix usa outro volume e fica somente em `zabbix_net`; o Zabbix Server não recebe acesso direto a `data_net`. A porta de depuração `127.0.0.1:5433` continua publicada apenas no loopback do host; não é uma porta pública da LAN. Prometheus participa de `bank_net` e `observability_net`; o autoscaler também precisa das duas para consultar métricas. O firewall participa de `edge_net` e `client_net` para separar o tráfego do navegador do tráfego sintético. Se algum CIDR conflitar com a rede local, VPN ou outra rede Docker da máquina, altere o bloco em `infra/docker-compose.yml` e a expectativa em `scripts/test-network.sh`.
### Matriz dos principais fluxos

| Origem | Destino | Protocolo/porta interna | Finalidade |
|---|---|---|---|
| Navegador/host | firewall | HTTP :80 (host :8080) | Única entrada principal da aplicação. |
| Load generator | firewall | HTTP :80 | Gerar tráfego sintético sem contornar a borda. |
| Firewall | gateway | HTTP :80 | Roteamento principal. |
| Firewall | gateway-standby | HTTP :80, recebido na porta interna 8081 do firewall | Alternativa manual, exposta localmente em :8090. |
| Gateway | frontend | HTTP :3000 | Entregar HTML, CSS, JavaScript e assets. |
| Gateway | auth-service | HTTP :3000 | Login, cadastro e OAuth. |
| Gateway | accounts-api | HTTP :3000 | Contas, extrato, transferências e Pix. |
| Gateway | payments-service | HTTP :3000 | Pagamento de contas. |
| Payments service | accounts-api | HTTP :3000 | Aplicar pagamento no ledger oficial do projeto. |
| Auth service / Accounts API | db | PostgreSQL :5432 | Persistência; as próprias rotas /health verificam conexão com o banco. |
| Prometheus | frontend / APIs | HTTP :3000, rota /metrics | Métricas da aplicação. |
| Prometheus | node-exporter / cAdvisor | HTTP :9100 / :8080 | Métricas de host e containers. |
| Prometheus | Alertmanager | HTTP :9093 | Publicação de alertas. |
| Grafana | Prometheus / Loki | HTTP :9090 / :3100 | Consultas de métricas e logs. |
| Alloy | Loki | HTTP :3100 | Enviar logs coletados dos containers. |
| Zabbix Server | Zabbix Agent 2 | TCP :10050 (rede interna) | Consultar métricas do PostgreSQL através do plugin oficial. |
| Zabbix Agent 2 | PostgreSQL `db` | TCP :5432 (somente `data_net`) | Consultas de monitoramento com papel `zbx_monitor` e `pg_monitor`. |
| Grafana | Zabbix Web/API | HTTP :8080 (rede interna) | Fonte de dados Zabbix; credencial `grafana_reader` com permissões de leitura. |
| Autoscaler | Prometheus | HTTP :9090 | Calcular escala usando tráfego observado. |

**Como verificar de verdade:** com a stack ligada, execute **bash scripts/test-network.sh** na raiz do repositório. O script identifica os nomes de rede criados pelo Compose, inicia probes temporários em cada rede e verifica serviços por DNS interno. Também confirma que o firewall responde em client_net, mas que o gateway não fica diretamente acessível dessa rede; testa as rotas pelo firewall e aguarda os alvos do Prometheus ficarem saudáveis. A CI executa os mesmos testes no GitHub Actions.

## Serviços e portas

Todas as portas publicadas são vinculadas a 127.0.0.1. Isso permite acesso local no host, mas não publica automaticamente esses serviços na LAN ou Internet.

| Serviço | URL/porta no host | Porta interna | Observações |
|---|---|---|---|
| Firewall + gateway principal | http://localhost:8080 | firewall :80 → gateway :80 | Entrada normal da aplicação. |
| Firewall + gateway standby | http://localhost:8090 | firewall :8081 → gateway-standby :80 | Alternativa manual. |
| Grafana | http://localhost:3001 | :3000 | Usuário/senha definidos em infra/.env. |
| Prometheus | http://localhost:9090 | :9090 | Use /targets para conferir os alvos coletados. |
| Alertmanager | http://localhost:9093 | :9093 | Estado dos alertas. |
| cAdvisor | http://localhost:8081 | :8080 | Métricas dos containers; não confundir com a porta interna 8081 do firewall. |
| node-exporter | http://localhost:9100 | :9100 | Métricas do host. |
| Zabbix Web | http://127.0.0.1:8082 | :8080 | Interface web; acesso local, login Admin com senha definida em infra/.env. |
| Loki | http://localhost:3100 | :3100 | Backend de logs. |
| PostgreSQL para depuração | localhost:5433 | :5432 | Acesso administrativo local; APIs não usam essa porta publicada. |
| Frontend / APIs / gateways internos | Sem porta HTTP própria no host | :3000 / :80 | Acesso por nomes DNS e redes Docker. |
| Alloy | Sem porta publicada | :12345 | Interface interna de prontidão/diagnóstico; coleta logs Docker e envia-os ao Loki. |

Volumes persistentes do Compose: db_data, prometheus_data, grafana_data, loki_data e zabbix_db_data. Reiniciar os containers não limpa os dados. O comando **docker compose down -v** remove os volumes e apaga os dados persistidos.

## Rotas do firewall e do API Gateway

O firewall executa primeiro os controles HTTP de borda (métodos permitidos, limite de corpo, rate limit, conexões e bloqueio de recursos sensíveis). Em seguida, encaminha a requisição para o gateway. **Não chame as APIs pelo nome do container a partir do navegador**: use os caminhos abaixo no host :8080.

| Caminho público | Método | Serviço interno | Caminho recebido pelo serviço |
|---|---|---|---|
| / | GET | frontend:3000 | / |
| /api/auth/health | GET | auth-service:3000 | /health |
| /api/auth/login | POST | auth-service:3000 | /login |
| /api/auth/signup | POST | auth-service:3000 | /signup |
| /api/auth/google | GET | auth-service:3000 | /google |
| /api/auth/google/callback | GET | auth-service:3000 | /google/callback |
| /api/accounts/health | GET | accounts-api:3000 | /health |
| /api/accounts/balance/me | GET | accounts-api:3000 | /balance/me |
| /api/accounts/me | GET | accounts-api:3000 | /me |
| /api/accounts/transactions | GET | accounts-api:3000 | /transactions |
| /api/accounts/transactions/{id} | GET | accounts-api:3000 | /transactions/{id} |
| /api/accounts/lookup/{identifier} | GET | accounts-api:3000 | /lookup/{identifier} |
| /api/accounts/transfers | POST | accounts-api:3000 | /transfers |
| /api/payments/health | GET | payments-service:3000 | /health |
| /api/payments/create | POST | payments-service:3000 | /create |
| /api/pix/keys | GET/POST | accounts-api:3000 | /pix/keys |
| /api/pix/keys/{id} | DELETE | accounts-api:3000 | /pix/keys/{id} |
| /api/pix/transfers | POST | accounts-api:3000 | /pix/transfers |

### Regras de roteamento

- O gateway remove o prefixo /api/auth/ antes de enviar a solicitação ao auth-service.
- O gateway remove /api/accounts/ antes de encaminhar para a Accounts API.
- O gateway remove /api/payments/ antes de encaminhar para o serviço de pagamentos.
- Para Pix, remove /api e preserva o prefixo /pix: /api/pix/keys vira /pix/keys na Accounts API. Não existe um microserviço Pix separado para evitar duplicar o dono das chaves e do ledger.
- Qualquer rota /api/ não mapeada retorna 404 no gateway; não deve cair silenciosamente na página inicial do frontend.
- /metrics e as rotas públicas de métricas por serviço são negadas no firewall e no gateway. /docs, /redoc, /openapi.json e caminhos de arquivos sensíveis também não são publicados.
- O teste de rota /api/pix/keys sem JWT deve retornar 401, sinalizando que o pedido chegou à API protegida; não deve retornar 404 ou 502.
- O gateway escuta apenas dentro das redes Docker. A configuração não publica diretamente portas do gateway, frontend ou APIs no host.

### Pix (API backend-only)

Todas as operações Pix exigem Authorization: Bearer <JWT>:

- GET /api/pix/keys lista as chaves do usuário autenticado.
- POST /api/pix/keys recebe {"keyType":"cpf"}, {"keyType":"email"} ou {"keyType":"random"}. O CPF vem do cadastro; o e-mail só é elegível quando confirmado pelo Google; a chave aleatória é gerada no servidor.
- DELETE /api/pix/keys/{id} remove apenas a chave pertencente à própria conta.
- POST /api/pix/transfers recebe {"pixKey":"chave cadastrada","amountCents":100} e o cabeçalho Idempotency-Key. O saldo e a transação são registrados pela mesma lógica atômica de transferências.
- CPF é normalizado para dígitos. A chave email depende de email_verified=true. A API impede cadastro de chaves para contas inativas e não aceita que o cliente escolha livremente a chave aleatória.

A API está implementada no backend, mas o frontend ainda não tem uma tela específica de gerenciamento Pix. Consulte também docs/pix-api.md.

## Funcionalidades do banco fictício

- Login local e cadastro de cliente com senha protegida por bcrypt.
- Login opcional com Google OAuth 2.0 (Authorization Code), state assinado e vinculado a cookie seguro para reduzir CSRF.
- Saldo, perfil, extrato com paginação/filtro, consulta de destinatário e comprovante.
- Transferência e pagamento com validação, transação SQL e idempotência para evitar débitos duplicados em repetição da mesma operação.
- Chaves Pix de CPF, e-mail verificado ou tipo aleatório; transferências Pix pelo ledger interno.
- Contas bloqueadas não enviam nem recebem transferências. A tentativa recusada fica visível ao iniciador, sem revelar informações indevidas ao destinatário.
- Dados sintéticos e gerador de carga para produzir séries de métricas.

Clientes de demonstração: cliente1 a cliente5, senha teste123. Troque/rotacione essas credenciais antes de qualquer demonstração compartilhada e nunca use dados pessoais ou senhas reais.

## Instalação e primeiro start

### Pré-requisitos

- Docker Engine instalado e ativo.
- Plugin Docker Compose v2 (docker compose version).
- Git e OpenSSL.
- Portas locais livres: 8080, 8090, 3001, 9090, 9093, 8081, 8082, 9100, 3100 e 5433.

### Passo a passo

Clone o projeto e entre na pasta:

~~~bash
git clone https://github.com/joao-henrike/CJ-PROJECT.git
cd CJ-PROJECT
cp infra/.env.example infra/.env
~~~

A stack usa `COMPOSE_PROJECT_NAME=cj-project` por padrão e não fixa nomes globais de containers. Isso evita reutilizar acidentalmente o volume de outro projeto chamado `banco-aurora`. Se estiver atualizando uma instalação antiga que usava esse nome, pare os containers antigos **sem apagar volumes** antes de iniciar a nova configuração:

~~~bash
sudo docker compose -p banco-aurora --env-file infra/.env -f infra/docker-compose.yml down
~~~

Esse comando remove os containers e as redes da stack antiga, mas preserva o volume `banco-aurora_db_data`. A stack nova usa o volume do projeto `cj-project`; não execute `down -v` a menos que queira apagar dados persistidos.

Edite infra/.env. Gere segredos fortes e independentes para POSTGRES_PASSWORD, DB_APP_PASSWORD, JWT_SECRET e GRAFANA_ADMIN_PASSWORD. Uma maneira simples de gerar cada valor é executar:

~~~bash
openssl rand -hex 32
~~~

Copie uma saída diferente para cada variável de senha/segredo, incluindo as quatro variáveis `ZABBIX_*` do exemplo. Não reutilize a senha do superusuário PostgreSQL na aplicação, no Zabbix ou no Grafana e nunca versione o arquivo infra/.env.

Suba o projeto a partir da pasta infra:

~~~bash
cd infra
docker compose config --quiet
docker compose up -d --build
docker compose ps
~~~

A primeira inicialização pode levar mais tempo porque as imagens são construídas e o PostgreSQL aplica os scripts de inicialização. Confira o estado com docker compose ps; a aplicação depende de healthchecks e aguarda a disponibilidade do banco.

Volte à raiz do repositório para executar os testes de ponta a ponta:

~~~bash
cd ..
bash scripts/test-firewall.sh
bash scripts/test-network.sh
~~~

### Parar e limpar

~~~bash
cd infra
docker compose down
~~~

Isso preserva os volumes. Para apagar também todos os dados persistidos:

~~~bash
docker compose down -v
~~~

O segundo comando é destrutivo: apaga os dados do Banco Aurora e do banco próprio do Zabbix, além do histórico do Prometheus, dados do Grafana e armazenamento do Loki.

## Configuração de variáveis e Google OAuth

O arquivo de referência é infra/.env.example. O Compose interrompe a inicialização quando os segredos obrigatórios estão vazios.

| Variável | Obrigatória? | Uso |
|---|---|---|
| POSTGRES_USER | Sim, tem valor padrão no exemplo | Usuário administrativo para bootstrap do banco. |
| POSTGRES_PASSWORD | Sim | Senha do usuário administrativo PostgreSQL, sobretudo na criação inicial do volume. |
| POSTGRES_DB | Sim, tem valor padrão | Nome do banco. |
| DB_APP_PASSWORD | Sim | Senha do usuário de execução bank_app, separado do administrador. |
| JWT_SECRET | Sim | Segredo compartilhado usado para validar tokens; use pelo menos 32 caracteres aleatórios. |
| GRAFANA_ADMIN_USER | Tem valor padrão | Usuário administrador do Grafana. |
| GRAFANA_ADMIN_PASSWORD | Sim | Senha administrativa do Grafana. |
| ZABBIX_DB_PASSWORD | Sim | Senha do banco PostgreSQL exclusivo do Zabbix. |
| ZABBIX_ADMIN_PASSWORD | Sim | Senha administrativa da interface do Zabbix; o bootstrap troca a senha inicial padrão. |
| ZABBIX_GRAFANA_PASSWORD | Sim | Senha do usuário Zabbix `grafana_reader`, com permissões de leitura limitadas aos grupos monitorados. |
| ZABBIX_PG_MONITOR_PASSWORD | Sim | Senha do papel `zbx_monitor` no PostgreSQL do Banco Aurora; recebe apenas o papel integrado `pg_monitor`. |
| GOOGLE_CLIENT_ID | Opcional em conjunto | Identificador do OAuth client do Google. |
| GOOGLE_CLIENT_SECRET | Opcional em conjunto | Segredo do OAuth client. |
| GOOGLE_CALLBACK_URL | Opcional em conjunto | URL de callback autorizada no Google Cloud. |
| PORTAL_BASE_URL | Opcional | URL para a qual o fluxo de OAuth volta, por padrão http://localhost:8080. |

### Ativar Google OAuth

1. Abra o Google Cloud Console e crie ou escolha um projeto.
2. Configure a tela de consentimento OAuth. Para testes, use o modo de teste e adicione os e-mails autorizados.
3. Crie uma credencial OAuth do tipo aplicativo Web.
4. Em URIs de redirecionamento autorizados, cadastre exatamente: http://localhost:8080/api/auth/google/callback.
5. Copie o Client ID, Client Secret e callback para infra/.env e reinicie os serviços.

O botão Google só fica ativo quando as variáveis necessárias estão configuradas. Sem credenciais, o fluxo Google responde 501 de forma controlada; o login local e o cadastro permanecem disponíveis. O serviço só confia em e-mail confirmado pelo Google para transformá-lo em chave Pix.

Para uma URL diferente de localhost, a callback cadastrada no Google, GOOGLE_CALLBACK_URL e PORTAL_BASE_URL precisam ser coerentes. HTTPS, domínio real e proxy confiável precisam ser configurados antes de expor o sistema remotamente.

## Banco de dados e migrações

A definição e os dados iniciais ficam em db/init. Entre as entidades do domínio estão clientes, usuários, contas, transações e chaves Pix. O banco usa PostgreSQL 16; o aplicativo conecta como bank_app, não como o usuário administrativo.

- **Volume novo:** os SQL em db/init são aplicados automaticamente na primeira inicialização do volume PostgreSQL.
- **Volume existente:** os scripts de bootstrap do PostgreSQL não são reaplicados automaticamente quando o diretório de dados já contém uma base inicializada.
- **Atualização de um banco existente:** faça backup antes e use bash scripts/migrate-db.sh conforme descrito em security/README.md. Essa rotina aplica somente as migrações incrementais previstas para esta versão.
- **CPFs duplicados após normalização:** a migração é interrompida deliberadamente para que o conflito seja corrigido, em vez de escolher um cliente silenciosamente.
- **Segredos do banco:** mudar variáveis de senha no .env não altera automaticamente a senha armazenada em um volume PostgreSQL já inicializado. Rotação de senha precisa ser feita no próprio PostgreSQL e refletida no ambiente. O healthcheck do serviço `db` testa a autenticação real de `bank_app`; se falhar, não apague o volume como primeiro passo. Confira se está usando um volume antigo e siga a seção de atualização da instalação acima.

Nunca rode a suíte de integração no banco de demonstração: os testes executam operações financeiras fictícias e criam registros. Use o Postgres descartável definido em infra/docker-compose.test.yml.

## Observabilidade

### Métricas e dashboards

- Prometheus coleta métricas de frontend, auth-service, accounts-api, payments-service, node-exporter e cAdvisor.
- Grafana apresenta o dashboard provisionado a partir de monitoring/grafana/provisioning.
- Alertmanager recebe as regras de monitoring/prometheus/alert-rules.yml.
- Métricas da aplicação incluem requisições e latência HTTP, falhas de login, transferências e pagamentos. Os nomes de métricas e labels são contratos usados por dashboards e autoscaler.
- Prometheus expõe o estado dos alvos em http://localhost:9090/targets.

### Logs

Os serviços escrevem logs JSON em stdout/stderr. Alloy descobre os containers através do Docker e encaminha logs ao Loki. Grafana é a interface para consultar as fontes de dados provisionadas. Os proxies não registram a query string e normalizam o caminho de `/api/accounts/lookup/:identifier`, evitando gravar OAuth `code`/`state`, CPF ou e-mail nos logs de acesso.

### Autoscaler opcional

O perfil autoscaling inicia apps/autoscaler. Ele consulta a taxa de requisições no Prometheus e ajusta réplicas via docker compose up --scale. Para evitar conceder controle privilegiado do host sem intenção, o perfil fica desativado por padrão. Ele monta o socket /var/run/docker.sock, cuja posse equivale, na prática, a amplo controle sobre o Docker do host. Construa todas as imagens antes de ativá-lo; o autoscaler escala contêineres, mas não deve ser usado para buildar imagens.

Para ativar conscientemente, a partir da pasta infra:

~~~bash
docker compose --profile autoscaling up -d --build
~~~

Veja apps/autoscaler/README.md para os limiares, limites de réplicas e detalhes operacionais.

## Zabbix: monitoramento do PostgreSQL

O Zabbix complementa o Prometheus; não o substitui. O Prometheus continua coletando métricas HTTP da aplicação, host e containers, enquanto Loki/Alloy centraliza logs. O Zabbix usa o template oficial **PostgreSQL by Zabbix agent 2** para métricas específicas do motor PostgreSQL.

- A interface local fica em `http://127.0.0.1:8082`. Use o usuário `Admin` e o valor de `ZABBIX_ADMIN_PASSWORD` em `infra/.env`.
- O bootstrap importa e atualiza o template oficial, registra o host `bank-db-postgresql` e cria o usuário `grafana_reader`. O processo é idempotente e não cria dashboard no Grafana.
- O template cobre conexões e sessões, uso de conexões, estatísticas por banco, commits/rollbacks, deadlocks, locks, cache hits, checkpoints/buffers, arquivos temporários, consultas lentas, WAL e status de arquivamento, conforme os itens e triggers incluídos pelo template upstream.
- O papel PostgreSQL `zbx_monitor` recebe `pg_monitor`; não é superusuário e não altera dados de negócio. O monitoramento usa credencial própria, separada da conta `bank_app`.
- O Zabbix mantém seu próprio PostgreSQL em `zabbix_db_data` dentro de `zabbix_net`. O Zabbix Server não participa de `data_net`; somente o agente conecta ao banco da aplicação para consultas de leitura. A porta web e os outros serviços não são publicados na LAN/Internet.
- No Grafana, a fonte provisionada chama-se **Zabbix** (UID `zabbix`). O app plugin e a fonte de dados são provisionados automaticamente. Nenhum dashboard Zabbix é provisionado.

São necessárias quatro novas variáveis secretas em `infra/.env`: `ZABBIX_DB_PASSWORD`, `ZABBIX_ADMIN_PASSWORD`, `ZABBIX_GRAFANA_PASSWORD` e `ZABBIX_PG_MONITOR_PASSWORD`. Gere quatro valores independentes com `openssl rand -hex 32`; não os publique em logs/issues. Para iniciar a integração após atualizar o clone:

~~~bash
docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps
~~~

Verifique a interface do Zabbix e, no Grafana, a saúde do datasource:
`http://127.0.0.1:8082`, `http://127.0.0.1:3001` e
`/api/datasources/uid/zabbix/health` em `http://127.0.0.1:3001`.
A primeira inicialização pode levar alguns minutos para criar o schema do Zabbix e começar a receber amostras do agente.

O template vem do repositório oficial do Zabbix, branch `release/7.4`, arquivo
[`template_db_postgresql_agent2.yaml`](https://github.com/zabbix/zabbix/blob/release/7.4/templates/db/postgresql_agent2/template_db_postgresql_agent2.yaml).
Consulte `monitoring/zabbix/README.md` para topologia e diagnóstico.

## Testes e CI

### Testes de backend

A suíte Python cobre testes unitários e de integração: autenticação, validação, JWT, OAuth, transferências, idempotência, pagamentos, Pix, isolamento de dados, concorrência, atomicidade e cenários contra PostgreSQL real.

Execute contra um Postgres descartável:

~~~bash
docker compose -f infra/docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from backend-tests
docker compose -f infra/docker-compose.test.yml down -v
~~~

A primeira linha retorna o resultado da suíte; a segunda remove os containers e os volumes temporários. Nunca substitua o banco de teste pelo banco de demonstração.

Para desenvolvimento local, a partir de apps/backend, instale requirements-test.txt e execute run-tests.sh com DB_* configuradas para um banco de teste. Sem essas variáveis, os testes que exigem banco são pulados; os unitários continuam rodando.

### Testes da stack

Com a aplicação principal em execução e o arquivo infra/.env configurado:

- bash scripts/test-firewall.sh valida health do firewall, frontend, bloqueios de rotas internas/arquivos sensíveis e rejeição de TRACE.
- bash scripts/test-network.sh valida o DNS e HTTP de cada rede, o acesso dos clientes apenas através do firewall, rotas de auth/accounts/payments/Pix e alvos saudáveis no Prometheus.

A GitHub Actions executa validação do Compose, sintaxe dos dois Nginx, testes backend com PostgreSQL temporário, verificações de sintaxe JavaScript, sobe a stack completa e executa os testes do firewall e da rede. O resultado da CI é a verificação automatizada de integração da revisão mais recente.

## Operação e diagnóstico

Execute comandos de Compose a partir da pasta infra, a menos que o comando mostre outro diretório.

~~~bash
# Estado e portas
docker compose ps
docker compose config --quiet

# Logs de um serviço, ou de vários serviços
docker compose logs -f firewall gateway gateway-standby
docker compose logs -f auth-service accounts-api payments-service
docker compose logs -f db prometheus grafana loki alloy

# Reiniciar apenas um serviço
docker compose restart accounts-api

# Validar as configurações Nginx montadas
docker compose exec firewall nginx -t
docker compose exec gateway nginx -t
docker compose exec gateway-standby nginx -t

# Inspecionar redes e volumes
docker network ls
docker volume ls
~~~

Se algum container estiver reiniciando, comece por docker compose ps e docker compose logs <serviço>. Se o acesso público falhar, verifique na ordem: firewall saudável, gateway saudável, health dos serviços, status do banco e então logs da API. Se a aplicação funciona mas Grafana não apresenta dados, consulte /targets no Prometheus e confirme se os jobs estão UP.

Os testes podem consumir a porta 8080 e recursos de CPU/RAM; pare a stack quando não precisar dela. O load-generator começa a trabalhar automaticamente e gera tráfego sintético contínuo.

## Segurança: controles e limites

### Controles implementados

- Segredos operacionais ficam em infra/.env, ignorado pelo Git. O segredo JWT fraco/vazio é rejeitado.
- O PostgreSQL separa o usuário administrativo do usuário de runtime bank_app.
- As portas são vinculadas a 127.0.0.1; o gateway, frontend e APIs não publicam portas próprias no host.
- O firewall limita os métodos a GET, HEAD, POST e OPTIONS, corpo HTTP a 100 KiB, autenticação a 5 requisições por segundo por IP (burst 10), outras APIs a 30 por segundo por IP (burst 60) e 40 conexões simultâneas por IP.
- O firewall bloqueia métricas, documentação automática, arquivos de configuração, pastas .git e URLs de dumps/backups. O gateway também bloqueia métricas como defesa em profundidade.
- Cabeçalhos básicos são aplicados, X-Powered-By é removido e logs do proxy não gravam query strings.
- OAuth usa state curto assinado, cookie HttpOnly/SameSite=Lax, comparação do state e validação do ID token.
- Transferências usam transação SQL e idempotency key; o mesmo pedido repetido não deve debitar novamente. As contas de origem/destino são verificadas e bloqueadas quando inativas.
- A migração normaliza CPF e sinaliza duplicatas. A chave Pix de e-mail depende de e-mail verificado.
- Documentação detalhada: apps/firewall/README.md e security/README.md.

### Limites relevantes

- O firewall é um filtro HTTP de camada 7; não substitui regras nftables/iptables do host nem NetworkPolicy do Kubernetes.
- HTTP sem TLS é usado porque o alvo é um laboratório local com portas presas a loopback. Não publique isso na Internet sem domínio, HTTPS, certificados, políticas de rede e configuração explícita de proxies confiáveis.
- client_net é interna. As redes compartilham apenas os containers que precisam conversar; isso não é uma promessa de comunicação irrestrita entre qualquer par de serviços.
- PostgreSQL é uma instância única, sem replicação nem failover automático. O gateway standby é uma via manual, não alta disponibilidade automática.
- O autoscaler exige o socket Docker e deve permanecer desligado quando não for necessário.
- JWT usa HS256 com segredo compartilhado; um ambiente de produção de alto risco exigiria gestão/rotação formal de chaves, controles adicionais de identidade e revisão de segurança.
- Os manifests Kubernetes são uma base de migração, não uma instalação pronta para produção: faltam domínio, TLS, políticas de rede específicas do cluster e validação no cluster de destino.
- O frontend ainda não tem package-lock.json, portanto a instalação de dependências usa as versões declaradas no package.json e suas faixas sem um lockfile versionado.
- O projeto não comprova conformidade regulatória ou certificação; os controles aqui têm finalidade didática.

## Kubernetes

A pasta k8s contém manifests para migrar a arquitetura ao Kubernetes: Deployments/Services, configuração de Ingress e rota separada do Pix para preservar o prefixo correto. O Ingress principal remove os prefixos comuns das APIs e o Ingress Pix reescreve /api/pix/(...) para /pix/(...). Esse recurso de reescrita depende do Ingress Controller compatível com as anotações declaradas.

Antes de aplicar em um cluster real, revise namespace, ingressClassName, política de acesso, secrets, recursos, storage, domínio e TLS; aplique NetworkPolicies adequadas; e teste a rota por rota. Instruções adicionais ficam em docs/kubernetes-migration.md.

## Estrutura do repositório

~~~text
.
├── infra/
│   ├── docker-compose.yml          # Stack principal, redes, volumes, healthchecks
│   ├── docker-compose.test.yml     # Postgres temporário e testes backend
│   └── .env.example                # Modelo de configuração, sem segredos
├── apps/
│   ├── frontend/                   # Interface web
│   ├── firewall/                   # Nginx: regras HTTP da borda
│   ├── gateway/                    # Nginx: Proxy/API Gateway e balanceamento
│   ├── backend/
│   │   ├── common/                 # JWT, configuração, métricas, logs, erros e DB
│   │   ├── auth-service/           # Login, cadastro e OAuth Google
│   │   ├── accounts-api/           # Conta, transferências, ledger e Pix
│   │   └── payments-service/       # Casos de uso de pagamento
│   ├── autoscaler/                 # Escala opcional via Docker Engine
│   └── load-generator/             # Tráfego sintético
├── db/init/                        # Schema, seed e migrações de inicialização
├── scripts/
│   ├── migrate-db.sh               # Migrações incrementais em banco existente
│   ├── test-firewall.sh            # Smoke test da borda HTTP
│   └── test-network.sh             # DNS/HTTP por rede e teste de rotas
├── monitoring/                     # Prometheus, Zabbix, alertas, Grafana
├── logging/                        # Loki e Alloy
├── monitoring/zabbix/               # Bootstrap idempotente, template PostgreSQL e agente
├── security/                       # Controles, operação e limitações de segurança
├── k8s/                            # Manifests de evolução para Kubernetes
├── docs/                           # Arquitetura, Pix, incidentes e migração K8s/backend
└── .github/workflows/ci.yml        # Pipeline automatizado
~~~

## Limitações e próximos passos

O escopo atual prioriza uma stack local funcional, testes reproduzíveis, observabilidade básica e separação de serviços. Itens para evoluir incluem: TLS e domínio para deployment remoto; NetworkPolicies; revisão final de compatibilidade de contratos; lockfile do frontend; dashboards adicionais para as cinco visões de governança; mais testes de segurança autorizados; e uma estratégia de alta disponibilidade/backup/restore de PostgreSQL. Integração com sistemas de pagamentos reais exigiria um projeto separado, credenciais e homologação formal — não é parte desta simulação.
