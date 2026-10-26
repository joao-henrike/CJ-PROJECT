# Banco Aurora — Plataforma de demonstração de banco e governança em cibersegurança

Projeto acadêmico de um banco fictício, executado em Docker Compose, com frontend, APIs Python/FastAPI, PostgreSQL, proxy reverso, firewall HTTP, monitoramento, logs centralizados e um autoscaler opcional.

> **Aviso:** todos os clientes, saldos, chaves e pagamentos são dados de laboratório. O Pix é simulado no ledger local: não existe integração com SPI/DICT do Banco Central e nenhuma movimentação real de dinheiro. Não use este repositório como sistema bancário de produção.

## Escalabilidade local

A stack é executada no próprio PC com Docker Compose: aplicações, PostgreSQL,
balanceamento, firewall, monitoramento, logs e autoscaler são containers locais.
O DNS do Docker e o Nginx distribuem tráfego entre réplicas, e Prometheus descobre
os alvos para dashboards e escalonamento. A primeira build precisa de Internet
para baixar imagens e dependências; os serviços da aplicação não são hospedados
em um provedor externo.

O autoscaler é opcional e monta o socket Docker, equivalente a acesso privilegiado
ao host. Ative-o apenas depois de ler [seu guia operacional](apps/autoscaler/README.md).
As réplicas ajudam com falhas de processos, mas não protegem contra a perda do PC,
do daemon Docker, da entrada local `edge-lb` nem das instâncias únicas dos bancos
e de parte da observabilidade.

## Escopo de infraestrutura

A implementação atual é exclusivamente local; não inclui módulos Terraform,
provisionamento AWS, bancos gerenciados, balanceadores gerenciados ou monitoramento
hospedado. Uma adaptação para AWS poderá ser feita em uma fase futura separada,
mas não é requisito, dependência nem parte desta entrega.

## Comece por aqui

O roteiro completo, incluindo configuração, primeiro acesso, testes, operação e diagnóstico, está em [**Guia de instalação e uso**](docs/guia-de-instalacao-e-uso.md). O repositório está privado na data desta documentação; é necessário ter permissão no GitHub para cloná-lo.

Requisitos: Git, Docker Engine em execução, Docker Compose v2, OpenSSL e as portas locais descritas no guia.

```bash
git clone https://github.com/joao-henrike/CJ-PROJECT.git
cd CJ-PROJECT
cp infra/.env.example infra/.env

# Gere valores diferentes para cada segredo e copie-os para infra/.env.
for name in POSTGRES_PASSWORD DB_APP_PASSWORD DB_EXPORTER_PASSWORD JWT_SECRET GRAFANA_ADMIN_PASSWORD ZABBIX_DB_PASSWORD ZABBIX_DB_ROOT_PASSWORD ZABBIX_ADMIN_PASSWORD; do
  printf '%s=' "$name"
  openssl rand -hex 32
done
${EDITOR:-nano} infra/.env

cd infra
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Depois que os serviços estiverem saudáveis, abra [http://localhost:8080](http://localhost:8080). Para uma demonstração local, os usuários sintéticos `cliente1` a `cliente5` usam a senha `teste123`; essas credenciais são exclusivas do laboratório. Não reutilize senhas reais. Para parar a stack, execute `docker compose down` dentro de `infra/`; **não use `down -v` a menos que queira apagar os volumes e os dados persistidos**.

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
- [Testes e CI](#testes-e-ci)
- [Operação e diagnóstico](#operação-e-diagnóstico)
- [Segurança: controles e limites](#segurança-controles-e-limites)
- [Kubernetes](#kubernetes)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Limitações e próximos passos](#limitações-e-próximos-passos)

## Documentação técnica e ordem de leitura

- [Guia de instalação e uso](docs/guia-de-instalacao-e-uso.md): download, configuração, primeira execução, acesso, testes e diagnóstico.
- [Arquitetura](docs/architecture.md): serviços, fluxos, redes, topologia e contratos.
- [Segurança e hardening](security/README.md): controles, limites e migrações de banco.
- [Backend Python](apps/backend/README.md): camadas, dependências, contratos e testes.
- [Firewall HTTP](apps/firewall/README.md): regras de borda e limites do filtro HTTP.
- [Autoscaler](apps/autoscaler/README.md): escalonamento opcional e privilégio do socket Docker.
- [Zabbix](monitoring/zabbix/README.md): verificações de disponibilidade, alertas sobre logs e operação do banco de métricas.
- [API Pix](docs/pix-api.md): endpoints e payloads de gerenciamento/transferência.
- [Migração para Kubernetes](docs/kubernetes-migration.md): manifests de referência e tarefas pendentes.
- [Incidente simulado](docs/incidente-simulado.md): evidências, métricas e limitações dos exercícios.
- [Registro de riscos](docs/registro-de-riscos.md): cenários, probabilidade/impacto, controles e ações pendentes.
- [Plano de testes de segurança](docs/plano-de-testes-seguranca.md): comandos reexecutáveis de validação local.
- [Relatório técnico-executivo](docs/relatorio-tecnico-executivo.md): resumo de arquitetura, testes e riscos residuais.
- [Roteiro de defesa](docs/roteiro-defesa.md): sequência de demonstração e perguntas esperadas.
- [Migração do backend Node para Python](docs/backend-python-migration.md): histórico, decisões e validações da migração.

## Visão geral

O projeto divide responsabilidades em serviços pequenos e com contratos HTTP explícitos:

- **Frontend:** interface web servida pelo Node.js/Express. Não contém a lógica financeira.
- **Auth service:** login local, cadastro, OAuth do Google e emissão de JWT.
- **Accounts API:** saldos, perfil, extrato, transferências, consulta de destinatário e gerenciamento de chaves Pix. É a única dona do ledger de transações e da tabela de chaves.
- **Payments service:** valida um pagamento e o encaminha à Accounts API, que aplica as regras e registra a movimentação no ledger.
- **Firewall HTTP:** filtro Nginx na borda; única entrada HTTP publicada para a aplicação.
- **API Gateway:** Nginx interno que roteia caminhos, resolve nomes via DNS do Docker e distribui tráfego entre réplicas.
- **PostgreSQL:** persistência das contas, usuários, chaves e transações fictícias.
- **Observabilidade:** Prometheus, Grafana, Alertmanager, cAdvisor, node-exporter, postgres-exporter, Loki, Alloy e Zabbix.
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

O gateway encaminha caminhos conhecidos para a API responsável. A API de pagamentos chama a Accounts API pela rede interna; ela não mantém um segundo ledger. As APIs de autenticação e contas conectam-se ao PostgreSQL usando o usuário de runtime de privilégio reduzido, chamado `bank_app`. O `postgres-exporter` usa a role `prometheus_exporter`/`pg_monitor` para métricas, enquanto o Zabbix consulta endpoints de health e Loki sem acesso direto ao banco transacional.

As duas instâncias do gateway usam a mesma configuração. A porta 8080 do firewall encaminha para o gateway principal; a porta 8090 encaminha para o gateway standby. A segunda porta é uma alternativa manual para testes, **não é failover automático**.

O Nginx do gateway consulta o DNS embutido do Docker (127.0.0.11) com validade de 10 segundos e usa proxy_pass com variável para evitar congelar a lista de IPs de réplicas no início. Isso permite descobrir réplicas quando o DNS do Docker as anuncia. A CI valida a sintaxe Nginx e também testa as rotas públicas e a conectividade por rede.

## Redes internas e comunicação entre containers

A aplicação usa cinco redes Docker com propósitos diferentes. Um container só resolve os nomes dos serviços conectados à(s) mesma(s) rede(s); isso é intencional — não queremos acesso irrestrito de todos os containers a todos os outros.

| Rede | Sub-rede IPv4 | Gateway da bridge | Tipo e participantes principais |
|---|---|---|---|
| `edge_net` | `172.30.10.0/24` | `172.30.10.1` | `bridge`: firewall, gateway e gateway-standby; entrada HTTP isolada. |
| `client_net` | `172.30.20.0/24` | `172.30.20.1` | `bridge` com `internal: true`: firewall e load-generator; sem saída direta para outras redes/Internet. |
| `bank_net` | `172.30.30.0/24` | `172.30.30.1` | `bridge`: gateways, frontend, APIs, Prometheus, autoscaler e Zabbix Agent 2; não inclui PostgreSQL. |
| `observability_net` | `172.30.40.0/24` | `172.30.40.1` | `bridge`: Prometheus, Alertmanager, exporters, Grafana, Loki, Alloy, Zabbix Server/Web/Agent 2 e seu MySQL exclusivo, autoscaler. |
| `data_net` | `172.30.50.0/24` | `172.30.50.1` | `bridge` com `internal: true`: PostgreSQL, auth-service, accounts-api e `postgres-exporter` (role `pg_monitor`). |

**DNS e atribuição de IP:** o Docker Embedded DNS atende em `127.0.0.11` dentro dos containers conectados às redes. Os serviços são encontrados por nomes estáveis do Compose — por exemplo, `gateway`, `accounts-api`, `payments-service` e `db` — e não por IP individual. Os IPs dos containers são atribuídos dinamicamente dentro dos CIDRs registrados; isso permite escalar réplicas sem endereços fixos conflitantes. O Nginx do API Gateway já consulta `127.0.0.11` com validade de 10 segundos. Os gateways listados acima são os gateways IP das bridges Docker, não o serviço Nginx chamado API Gateway.

**Isolamento do banco:** PostgreSQL não compartilha `bank_net` com o gateway e o serviço de pagamentos; ele fica em `data_net`, uma rede interna. `auth-service`, `accounts-api` e `postgres-exporter` participam de `data_net`; somente o exporter precisa ler métricas e usa `pg_monitor`. Zabbix não se conecta diretamente ao PostgreSQL transacional. A porta de depuração `127.0.0.1:5433` continua publicada apenas no loopback do host; não é uma porta pública da LAN. Prometheus participa de `bank_net` e `observability_net`; o autoscaler também precisa das duas para consultar métricas. O firewall participa de `edge_net` e `client_net` para separar o tráfego do navegador do tráfego sintético. Se algum CIDR conflitar com a rede local, VPN ou outra rede Docker da máquina, altere o bloco em `infra/docker-compose.yml` e a expectativa em `scripts/test-network.sh`.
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
| postgres-exporter | db | PostgreSQL :5432 | Lê estatísticas com role `prometheus_exporter` e privilégio `pg_monitor`; não usa `bank_app`. |
| Prometheus | postgres-exporter | HTTP :9187 `/metrics` | Métricas PostgreSQL: disponibilidade, conexões, transações, I/O e estatísticas expostas pelo exporter. |
| Zabbix Agent 2 | Loki | HTTP :3100, LogQL | Consulta contagens agregadas de erros críticos, banco, HTTP 5xx, autenticação, falhas transacionais e sinais de segurança. |
| Zabbix Agent 2 | serviços de aplicação e proxies | HTTP interno | Verifica endpoints de health; envia os resultados ao Zabbix Server pela porta interna :10051. |
| Zabbix Server / Web | zabbix-db | MySQL :3306 | Banco exclusivo de configuração e histórico do Zabbix, separado do PostgreSQL transacional. |
| Prometheus | frontend / APIs | HTTP :3000, rota /metrics | Métricas da aplicação. |
| Prometheus | node-exporter / cAdvisor | HTTP :9100 / :8080 | Métricas de host e containers. |
| Prometheus | Alertmanager | HTTP :9093 | Publicação de alertas. |
| Grafana | Prometheus / Loki | HTTP :9090 / :3100 | Consultas de métricas e logs. |
| Alloy | Loki | HTTP :3100 | Enviar logs coletados dos containers. |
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
| Loki | http://localhost:3100 | :3100 | Backend de logs; consulte as linhas completas pelo Grafana. |
| Zabbix Web | http://localhost:8082 | :8080 | Interface de monitoramento; Admin e senha definida em `ZABBIX_ADMIN_PASSWORD`. O bootstrap troca a senha padrão na primeira inicialização. |
| PostgreSQL para depuração | localhost:5433 | :5432 | Acesso administrativo local; APIs não usam essa porta publicada. |
| Frontend / APIs / gateways internos | Sem porta HTTP própria no host | :3000 / :80 | Acesso por nomes DNS e redes Docker. |
| Alloy | Sem porta publicada | :12345 | Interface interna de prontidão/diagnóstico; coleta logs Docker e envia-os ao Loki. |
| postgres-exporter | Sem porta publicada | :9187 | Métricas do PostgreSQL disponíveis apenas na rede de observabilidade. |
| Zabbix Server / Agent 2 / MySQL | Sem portas publicadas | :10051 / :10050 / :3306 | Comunicação interna entre os componentes do Zabbix. |

Volumes persistentes do Compose: db_data, prometheus_data, grafana_data, loki_data, alloy_data e zabbix_db_data. Reiniciar os containers não limpa os dados. O comando **docker compose down -v** remove os volumes e apaga os dados persistidos.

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
- Portas locais livres: 8080, 8090, 3001, 8082, 9090, 9093, 8081, 9100, 3100 e 5433.

### Passo a passo

Clone o projeto e entre na pasta:

~~~bash
git clone https://github.com/joao-henrike/CJ-PROJECT.git
cd CJ-PROJECT
cp infra/.env.example infra/.env
~~~

Edite infra/.env. Gere segredos fortes e independentes para `POSTGRES_PASSWORD`, `DB_APP_PASSWORD`, `DB_EXPORTER_PASSWORD`, `JWT_SECRET`, `GRAFANA_ADMIN_PASSWORD`, `ZABBIX_DB_PASSWORD`, `ZABBIX_DB_ROOT_PASSWORD` e `ZABBIX_ADMIN_PASSWORD`. Use uma saída diferente para cada variável. Para `ZABBIX_ADMIN_PASSWORD`, use pelo menos 24 caracteres aleatórios; o bootstrap troca a senha inicial padrão. Para gerar cada segredo:

~~~bash
openssl rand -hex 32
~~~

Copie uma saída diferente para cada variável de senha/segredo. Não reutilize a senha do superusuário PostgreSQL na aplicação e nunca versione o arquivo infra/.env.

Suba o projeto a partir da pasta infra:

~~~bash
cd infra
docker compose config --quiet
docker compose up -d --build
docker compose ps
~~~

A primeira inicialização pode levar mais tempo porque as imagens são construídas e o PostgreSQL aplica os scripts de inicialização. Confira o estado com docker compose ps; a aplicação depende de healthchecks e aguarda a disponibilidade do banco.

Quando os serviços estiverem saudáveis, abra http://localhost:8080. Para uma demonstração local, os usuários sintéticos cliente1 a cliente5 usam a senha teste123. Essas credenciais não são seguras para ambientes compartilhados; nunca use dados pessoais ou senhas reais. Os demais endereços locais, as verificações e os passos de diagnóstico estão no [guia de instalação e uso](docs/guia-de-instalacao-e-uso.md).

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

O segundo comando é destrutivo: apaga os volumes de banco transacional, métricas, dashboards, logs e o banco próprio do Zabbix.

## Configuração de variáveis e Google OAuth

O arquivo de referência é infra/.env.example. O Compose interrompe a inicialização quando os segredos obrigatórios estão vazios.

| Variável | Obrigatória? | Uso |
|---|---|---|
| POSTGRES_USER | Sim, tem valor padrão no exemplo | Usuário administrativo para bootstrap do banco. |
| POSTGRES_PASSWORD | Sim | Senha do usuário administrativo PostgreSQL, sobretudo na criação inicial do volume. |
| POSTGRES_DB | Sim, tem valor padrão | Nome do banco. |
| DB_APP_PASSWORD | Sim | Senha do usuário de execução `bank_app`, separado do administrador. |
| DB_EXPORTER_PASSWORD | Sim | Senha do usuário `prometheus_exporter`, com role `pg_monitor` para métricas; não é credencial da aplicação. |
| ZABBIX_DB_PASSWORD | Sim | Senha do usuário MySQL usado pelo Zabbix Server e pela interface Web. |
| ZABBIX_DB_ROOT_PASSWORD | Sim | Senha administrativa do MySQL exclusivo do Zabbix. |
| ZABBIX_ADMIN_PASSWORD | Sim | Senha forte para o usuário `Admin` da interface Zabbix; deve ter pelo menos 24 caracteres. |
| JWT_SECRET | Sim | Segredo compartilhado usado para validar tokens; use pelo menos 32 caracteres aleatórios. |
| GRAFANA_ADMIN_USER | Tem valor padrão | Usuário administrador do Grafana. |
| GRAFANA_ADMIN_PASSWORD | Sim | Senha administrativa do Grafana. |
| GOOGLE_CLIENT_ID | Opcional em conjunto | Identificador do OAuth client do Google. |
| GOOGLE_CLIENT_SECRET | Opcional em conjunto | Segredo do OAuth client. |
| GOOGLE_CALLBACK_URL | Opcional em conjunto | Callback da integração externa opcional com Google OAuth; não é necessária para executar a stack local. |
| PORTAL_BASE_URL | Opcional | URL para a qual o fluxo de OAuth volta, por padrão http://localhost:8080. |

### Login Google (integração externa opcional)

Para uma demonstração totalmente local, mantenha `GOOGLE_CLIENT_ID`,
`GOOGLE_CLIENT_SECRET` e `GOOGLE_CALLBACK_URL` vazias. O cadastro e o login
local continuam funcionando sem credenciais de terceiros. Ativar Google OAuth
exige uma configuração externa de identidade e não faz parte da infraestrutura
local nem é necessário para iniciar, testar ou demonstrar a aplicação.

O botão Google só fica ativo quando as variáveis necessárias estão configuradas.
Sem credenciais, o fluxo Google responde 501 de forma controlada; o login local
e o cadastro permanecem disponíveis. O serviço só confia em e-mail confirmado
pelo Google para transformá-lo em chave Pix.

## Banco de dados e migrações

A definição e os dados iniciais ficam em db/init. Entre as entidades do domínio estão clientes, usuários, contas, transações e chaves Pix. O banco usa PostgreSQL 16; o aplicativo conecta como bank_app, não como o usuário administrativo.

- **Volume novo:** os SQL em db/init são aplicados automaticamente na primeira inicialização do volume PostgreSQL.
- **Volume existente:** os scripts de bootstrap do PostgreSQL não são reaplicados automaticamente quando o diretório de dados já contém uma base inicializada.
- **Atualização de um banco existente:** faça backup antes e use bash scripts/migrate-db.sh conforme descrito em security/README.md. Essa rotina aplica somente as migrações incrementais previstas para esta versão.
- **CPFs duplicados após normalização:** a migração é interrompida deliberadamente para que o conflito seja corrigido, em vez de escolher um cliente silenciosamente.
- **Segredos do banco:** mudar variáveis de senha no .env não altera automaticamente a senha armazenada em um volume PostgreSQL já inicializado. Rotação de senha precisa ser feita no próprio PostgreSQL e refletida no ambiente.

Nunca rode a suíte de integração no banco de demonstração: os testes executam operações financeiras fictícias e criam registros. Use o Postgres descartável definido em infra/docker-compose.test.yml.

## Observabilidade

### Métricas e dashboards

- Prometheus coleta métricas do frontend, das APIs, node-exporter, cAdvisor e `postgres-exporter`. O exporter consulta o PostgreSQL por meio de uma conta de monitoramento de privilégio limitado.
- Grafana apresenta o dashboard provisionado a partir de `monitoring/grafana/provisioning` e consulta Prometheus e Loki.
- **Zabbix** fica em [http://localhost:8082](http://localhost:8082). O bootstrap inicial configura os itens e alertas e troca a senha de fábrica por `ZABBIX_ADMIN_PASSWORD`.
- Alertmanager recebe as regras de monitoring/prometheus/alert-rules.yml.
- Métricas da aplicação incluem requisições e latência HTTP, falhas de login, transferências e pagamentos. Os nomes de métricas e labels são contratos usados por dashboards e autoscaler.
- Prometheus expõe o estado dos alvos em http://localhost:9090/targets.

### Logs

Os serviços escrevem logs JSON em stdout/stderr e os proxies mantêm logs JSON de acesso. O PostgreSQL registra eventos de conexão, desconexão, espera por locks e checkpoints em stderr; não registra todas as instruções SQL, para evitar expor parâmetros e dados sensíveis. Alloy descobre os containers Docker e encaminha logs ao Loki; Grafana é a interface para consultar as linhas completas. O Zabbix Agent 2 consulta o Loki a cada minuto e envia somente contagens agregadas dos últimos cinco minutos para seis categorias: erros críticos, falhas de banco/conexão, HTTP 5xx, falhas de autenticação, falhas transacionais e sinais de segurança. Isso evita copiar corpos de log potencialmente sensíveis para o histórico do Zabbix. Um item adicional conta as entradas recebidas pelo Loki e alerta quando a ingestão fica zerada por cinco minutos. Os proxies não registram a query string e normalizam o caminho de `/api/accounts/lookup/:identifier`, evitando gravar OAuth `code`/`state`, CPF ou e-mail nos logs de acesso.

### Autoscaler opcional

O perfil autoscaling inicia apps/autoscaler. Ele consulta a taxa de requisições no Prometheus e ajusta réplicas via docker compose up --scale. Para evitar conceder controle privilegiado do host sem intenção, o perfil fica desativado por padrão. Ele monta o socket /var/run/docker.sock, cuja posse equivale, na prática, a amplo controle sobre o Docker do host. Construa todas as imagens antes de ativá-lo; o autoscaler escala contêineres, mas não deve ser usado para buildar imagens.

Para ativar conscientemente, a partir da pasta infra:

~~~bash
docker compose --profile autoscaling up -d --build
~~~

Veja apps/autoscaler/README.md para os limiares, limites de réplicas e detalhes operacionais.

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
- bash scripts/test-network.sh valida DNS/HTTP das redes, isolamento, réplicas, rotas e alvos Prometheus.
- bash scripts/test-load-balancing.sh confirma que requests reais alcançam pelo menos dois upstreams frontend.
- bash scripts/test-backup-restore.sh verifica um archive PostgreSQL e restaura em um banco temporário.
- scripts/test-autoscaling.sh verifica scale-out e scale-in reais usando apenas o override de teste.
- promtool executa `monitoring/prometheus/alert-tests.yml` com séries sintéticas para validar a regra de falhas de login.
- `python3 scripts/collect-baseline.py --duration-seconds 300 --interval-seconds 15` coleta a baseline local, gera JSONL em `evidence/baseline/` e resume min/média/p95/máx. A CI arquiva uma amostra de 60s em `normal-load-baseline`; baseline curta não é SLA nem representa todos os perfis de carga.

A GitHub Actions valida os dois Compose files, Nginx/Alloy, regras Prometheus por `promtool`, testes backend, sintaxe/estática/YAML e executa smoke test bancário, firewall/rede, distribuição do balanceador, backup/restauração e autoscaling real. Consulte a execução mais recente antes de considerar a revisão aprovada; uma declaração de teste no código não substitui resultado verde da CI.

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

# Backup PostgreSQL validado (executar o script na raiz do repositório)
cd ..
bash scripts/backup-db.sh
bash scripts/test-backup-restore.sh
cd infra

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

Os manifests são apenas referência para um experimento futuro em Kubernetes local; eles não são necessários para executar a stack atual. Não aplique sem antes revisar nomes de imagens, armazenamento, rede e ingress. Veja docs/kubernetes-migration.md.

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
├── security/                       # Controles, operação e limitações de segurança
├── k8s/                            # Manifests de evolução para Kubernetes
├── docs/                           # Arquitetura, Pix, incidentes e migração K8s/backend
└── .github/workflows/ci.yml        # Pipeline automatizado
~~~

## Limitações e próximos passos

O escopo atual prioriza a stack local, testes reproduzíveis, observabilidade e separação de serviços. Próximos passos incluem revisão de compatibilidade de contratos, lockfile do frontend, dashboards adicionais, testes de segurança autorizados e procedimentos locais de backup/restore do PostgreSQL. A adaptação para AWS, se decidida, deve ocorrer em uma fase futura separada, com arquitetura e testes próprios; não integra esta implementação. Integração com sistemas de pagamentos reais exige projeto, credenciais e homologação separados.
