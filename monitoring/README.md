# Monitoramento e observabilidade — Banco Aurora

> **Documentação técnica consolidada (03/11/2026):** [índice atualizado, diagramas Draw.io, operação, serviços, segurança e validação](../docs/README.md). Este guia histórico/especializado permanece disponível e foi preservado.

Este documento é a referência operacional central para **métricas, dashboards, alertas, logs, coleta de MariaDB, diagnóstico e autoscaling** do CJ-PROJECT. Ele descreve a configuração presente no repositório, sem tratar componentes planejados como se já estivessem implementados.

> **Escopo:** ambiente de laboratório acadêmico em Docker Compose. Os serviços de observabilidade são publicados apenas em loopback por padrão. Não exponha essas portas diretamente à LAN ou à Internet sem autenticação, TLS, firewall e revisão de configuração.

## Índice

- [Visão geral](#visão-geral)
- [Arquitetura e responsabilidades](#arquitetura-e-responsabilidades)
- [URLs e portas locais](#urls-e-portas-locais)
- [Serviços e versões declaradas](#serviços-e-versões-declaradas)
- [Métricas Prometheus](#métricas-prometheus)
- [Dashboard do Grafana](#dashboard-do-grafana)
- [Alertas e Alertmanager](#alertas-e-alertmanager)
- [Logs com Alloy e Loki](#logs-com-alloy-e-loki)
- [Monitoramento MariaDB com Zabbix](#monitoramento-mariadb-com-zabbix)
- [Autoscaler opcional](#autoscaler-opcional)
- [Inicialização e operação](#inicialização-e-operação)
- [Verificação e testes](#verificação-e-testes)
- [Diagnóstico de falhas](#diagnóstico-de-falhas)
- [Segurança, retenção e limites conhecidos](#segurança-retenção-e-limites-conhecidos)
- [Mapa dos arquivos](#mapa-dos-arquivos)

## Visão geral

O stack usa componentes distintos para responsabilidades distintas:

| Necessidade | Componente | Responsabilidade atual |
|---|---|---|
| Métricas da aplicação | Prometheus | Coleta endpoints /metrics dos serviços instrumentados. |
| Host e containers | node-exporter + cAdvisor | Métricas do host e consumo de recursos dos containers Docker. |
| Consulta e visualização | Grafana | Interface para datasources Prometheus, Loki e Zabbix. |
| Alertas por regras | Prometheus | Avalia as regras em monitoring/prometheus/alert-rules.yml. |
| Agrupamento/roteamento de alertas | Alertmanager | Recebe alertas do Prometheus; não há receptor externo configurado neste MVP. |
| Logs | Grafana Alloy | Descobre containers Docker e encaminha seus logs ao Loki. |
| Armazenamento e consulta de logs | Loki | Guarda e consulta logs no volume local. |
| Métricas específicas do MariaDB | Zabbix Server + Agent 2 | Usa o template oficial MySQL/MariaDB contra o banco transacional. |
| Ajuste de réplicas | Autoscaler opcional | Consulta taxa de requisições no Prometheus e escala serviços via Docker Compose quando habilitado. |

Prometheus e Zabbix **não são substitutos**. Prometheus concentra métricas HTTP, de processo, host e containers; Zabbix complementa com itens especializados do MariaDB. Alloy/Loki ficam responsáveis por logs. Grafana reúne consultas às três fontes, mas a presença de uma fonte de dados não significa que existam painéis para ela.

## Arquitetura e responsabilidades

~~~text
Frontend / Auth / Accounts / Payments ── /metrics ──> Prometheus
Node Exporter ───────────────────────────────────────> Prometheus
cAdvisor ────────────────────────────────────────────> Prometheus

Prometheus ── regras e alertas ──> Alertmanager

Containers Docker ── Docker API/socket ──> Alloy ── push ──> Loki

Grafana ── consulta ──> Prometheus
Grafana ── consulta ──> Loki
Grafana ── plugin/datasource ──> API Zabbix

MariaDB do Banco Aurora <── consultas de leitura ── Zabbix Agent 2
                                              │
                                       Zabbix Server
                                              │
                                       PostgreSQL Zabbix
~~~

### Limites de rede relevantes

As redes e suas sub-redes são definidas em **infra/docker-compose.yml**:

| Rede | Sub-rede | Isolamento / função |
|---|---|---|
| edge_net | 172.30.10.0/24 | Firewall e gateways. |
| client_net | 172.30.20.0/24 | Interna; tráfego sintético pelo firewall. |
| bank_net | 172.30.30.0/24 | Plano transacional e comunicação com Prometheus. |
| observability_net | 172.30.40.0/24 | Prometheus, Grafana, exporters, Alertmanager, Loki, Alloy e a interface web/API do Zabbix. |
| data_net | 172.30.50.0/24 | Interna; MariaDB transacional e serviços que precisam acessá-lo. O Agent 2 também participa para executar consultas de monitoramento. |
| zabbix_net | 172.30.60.0/24 | Interna; banco próprio do Zabbix, Server, Web/API, Agent 2 e bootstrap. |

O Zabbix Server não está conectado à rede de dados da aplicação. O Agent 2 participa de **zabbix_net** e **data_net**; a conta `zbx_monitor` usa privilégios de monitoramento MariaDB e não tem permissão de escrita. A interface/API web do Zabbix também participa de **observability_net** para o datasource do Grafana conseguir consultá-la.

Os endereços são privados do host Docker. A comunicação entre containers deve usar DNS do Compose e nomes de serviços, e não IPs efêmeros.

## URLs e portas locais

Com a stack em execução na mesma máquina, os endereços padrão são:

| Serviço | URL local | Uso |
|---|---|---|
| Aplicação / firewall | http://127.0.0.1:8080 | Entrada HTTP do Banco Aurora. |
| Gateway standby via firewall | http://127.0.0.1:8090 | Caminho alternativo para testes; failover manual. |
| Grafana | http://127.0.0.1:3001 | Dashboards e consulta às fontes de dados. |
| Prometheus | http://127.0.0.1:9090 | Consultas PromQL, targets e alertas. |
| Targets do Prometheus | http://127.0.0.1:9090/targets | Estado dos alvos de scrape. |
| Alertas do Prometheus | http://127.0.0.1:9090/alerts | Regras e alertas ativos. |
| Alertmanager | http://127.0.0.1:9093 | Alertas recebidos e estado de agrupamento/roteamento. |
| cAdvisor | http://127.0.0.1:8081 | Métricas de containers. |
| node-exporter | http://127.0.0.1:9100/metrics | Métricas expostas pelo exporter. |
| Loki | http://127.0.0.1:3100 | API HTTP do Loki; consulta humana preferencialmente pelo Grafana. |
| Zabbix | http://127.0.0.1:8082 | Interface e API JSON-RPC. |
| MariaDB da aplicação | 127.0.0.1:3307 | Porta local opcional para ferramentas de administração. Não é uma interface pública do banco. |

As portas publicadas pelo Compose devem permanecer vinculadas a **127.0.0.1**. O Zabbix Server e o Agent 2 não publicam portas para o host. Alloy não publica sua porta HTTP no host.

A URL local não é acessível por outro computador usando o IP da máquina; isso é intencional para o laboratório. Em uma configuração remota, revise autenticação, TLS, firewall, exposição de serviços e gestão de segredos antes de alterar os binds.

## Serviços e versões declaradas

As versões abaixo são as tags configuradas atualmente em **infra/docker-compose.yml**; a tabela não é uma afirmação de que sejam as versões upstream mais recentes.

| Serviço | Imagem/tag declarada |
|---|---|
| Prometheus | prom/prometheus:v3.13.5 |
| Grafana | grafana/grafana:13.2.4 |
| Alertmanager | prom/alertmanager:v0.34.1 |
| cAdvisor | ghcr.io/google/cadvisor:v0.60.6 |
| node-exporter | prom/node-exporter:v1.12.1 |
| Loki | grafana/loki:3.7.8 |
| Alloy | grafana/alloy:v1.21.3 |
| Zabbix Server | zabbix/zabbix-server-pgsql:alpine-7.4.16 |
| Zabbix Web | zabbix/zabbix-web-nginx-pgsql:alpine-7.4.16 |
| Zabbix Agent 2 | zabbix/zabbix-agent2:alpine-7.4.16 |
| Plugin Zabbix para Grafana | alexanderzobnin-zabbix-app@6.10.1 |
| MariaDB da aplicação | mariadb:11.4 |
| PostgreSQL dedicado ao Zabbix | postgres:16-alpine |

### Limites de recursos e hardening dos containers

Os valores são **limites máximos por container**, não reservas garantidas. Quando um serviço tem réplicas, cada réplica recebe seu próprio limite; o autoscaler pode elevar a quantidade até os máximos declarados anteriormente. Eles são valores iniciais conservadores para o laboratório, não resultados de benchmark. Ajuste após observar o consumo real com `docker stats`. Somando os limites de memória com as quantidades máximas do autoscaler e o perfil mobile ativo, o teto teórico da stack fica em aproximadamente **9,53 GiB** (9.760 MiB). Esse cálculo soma limites por réplica; não inclui o sistema operacional, o daemon Docker, outros processos do host nem margem de segurança. O consumo real pode ser menor, mas a máquina precisa ter folga para esses componentes.

| Serviço | CPU máxima | Memória máxima | PIDs |
|---|---:|---:|---:|
| firewall, gateway e gateway-standby | 0,25 | 128 MiB | 64 |
| frontend (2 iniciais; até 4) | 0,50 | 192 MiB | 128 |
| auth-service (2 iniciais; até 4) | 0,50 | 256 MiB | 128 |
| accounts-api (2 iniciais; até 6) | 0,75 | 384 MiB | 128 |
| payments-service (2 iniciais; até 3) | 0,50 | 192 MiB | 128 |
| autoscaler | 0,25 | 128 MiB | 64 |
| load-generator | 0,25 | 128 MiB | 64 |
| MariaDB da aplicação | 1,00 | 768 MiB | 256 |
| Zabbix DB / Server | 0,50 | 384 MiB cada | 128 / 256 |
| Zabbix Web | 0,50 | 192 MiB | 128 |
| Zabbix Agent 2 | 0,25 | 96 MiB | 128 |
| Zabbix bootstrap | 0,25 | 128 MiB | 64 |
| Prometheus | 0,75 | 512 MiB | 256 |
| Alertmanager | 0,25 | 96 MiB | 64 |
| node-exporter | 0,25 | 64 MiB | 64 |
| cAdvisor | 0,35 | 192 MiB | 128 |
| Grafana | 0,50 | 384 MiB | 128 |
| Loki | 0,50 | 384 MiB | 256 |
| Alloy | 0,25 | 96 MiB | 128 |
| Mobile/Expo (perfil opcional) | 0,75 | 768 MiB | 256 |

O Compose aplica `no-new-privileges` e um limite de PIDs a todos os serviços. Os containers do frontend, APIs, gerador de carga, bootstrap e componentes de observabilidade selecionados também usam filesystem raiz somente-leitura; os diretórios temporários necessários ficam em `tmpfs`, e os diretórios de dados continuam em volumes graváveis. Os serviços listados com hardening adicional descartam todas as capabilities Linux. Nginx mantém as capabilities padrão necessárias para iniciar nas portas 80/8081.

**Limites importantes:** MariaDB e os serviços Zabbix não receberam `cap_drop: ALL` nem filesystem somente-leitura porque suas imagens de runtime inicializam usuários, permissões e diretórios de dados. cAdvisor e node-exporter mantêm leitura de recursos do host para cumprir a função de monitoramento, sem `privileged: true`.

**Socket Docker:** Alloy ainda precisa consultar o Docker socket para descobrir containers; a montagem `:ro` não transforma a API Docker em uma API de leitura restrita. O autoscaler, quando ativado pelo perfil `autoscaling`, recebe o socket com escrita e pode controlar o daemon/host. Mantenha esse perfil desligado quando não estiver testando autoscaling.

## Métricas Prometheus

### Configuração da coleta

Arquivo principal: **monitoring/prometheus/prometheus.yml**.

- Intervalo global de coleta: **15 segundos**.
- Intervalo global de avaliação de regras: **15 segundos**.
- Retenção configurada do TSDB: **15 dias**, definida nos argumentos do serviço Prometheus no Compose.
- Regras carregadas de **/etc/prometheus/alert-rules.yml**, montado a partir de **monitoring/prometheus/alert-rules.yml**.
- O Prometheus envia alertas para **alertmanager:9093** na rede Docker.

### Jobs definidos atualmente

| Job | Alvo configurado | O que representa |
|---|---|---|
| prometheus | localhost:9090 | O próprio Prometheus. |
| node-exporter | node-exporter:9100 | Métricas do host coletadas pelo exporter. |
| cadvisor | cadvisor:8080 | Métricas de containers. |
| frontend | frontend:3000, caminho /metrics | Métricas do serviço de frontend. |
| auth-service | auth-service:3000, caminho /metrics | Métricas de autenticação. |
| accounts-api | accounts-api:3000, caminho /metrics | Métricas do serviço de contas e ledger. |
| payments-service | payments-service:3000, caminho /metrics | Métricas de pagamentos. |

O Prometheus consulta diretamente os nomes dos serviços na rede Docker; não usa o firewall nem o gateway para acessar endpoints internos de métricas. Verifique **/targets** para saber se os alvos estão UP. O nome do job atual é **frontend**, não **portal**.

### Métricas de negócio e HTTP

Os nomes e labels são contratos entre instrumentação, consultas de dashboard, regras de alerta e autoscaler. Entre os contratos utilizados pelo projeto estão:

| Métrica | Labels usados | Interpretação |
|---|---|---|
| bank_http_requests_total | servico, rota, metodo, status | Contador de requisições HTTP. |
| bank_http_request_duration_seconds | servico, rota, metodo, status | Histograma de duração HTTP; Prometheus também expõe séries _sum e _count. |
| bank_transfers_total | status | Total de transferências, incluindo sucesso e falha. |
| bank_login_attempts_total | result | Tentativas de login por resultado. |
| bank_signups_total | provider, result | Cadastros por método e resultado, quando o serviço expõe essa série. |
| bank_payments_total | status | Total de pagamentos por resultado, quando há amostras. |
| container_cpu_usage_seconds_total | name e labels do cAdvisor | Tempo de CPU consumido pelos containers. |
| container_memory_usage_bytes | name e labels do cAdvisor | Memória usada por containers. |

Nem toda métrica de domínio terá amostras se não tiver ocorrido o evento correspondente. Por exemplo, contadores de transferências e falhas de login podem aparecer apenas depois de tráfego que gere esses eventos. Um alvo UP prova que o scrape funciona, não que todos os eventos de negócio foram executados.

### Consultas úteis

Na interface do Prometheus, experimente:

~~~promql
up
~~~

~~~promql
sum by (servico) (rate(bank_http_requests_total[1m]))
~~~

~~~promql
sum(rate(bank_transfers_total{status="failed"}[5m]))
~~~

~~~promql
sum(rate(bank_login_attempts_total{result="failure"}[5m]))
~~~

~~~promql
container_memory_usage_bytes{name!=""}
~~~

A ausência de dados pode significar: alvo DOWN, intervalo ainda sem amostras, métrica não exposta pelo processo, ou evento de negócio ainda não ocorrido. Confirme primeiro **/targets** e depois a consulta específica.

### O que ainda não é coletado pelo Prometheus

- O Nginx de firewall/gateway não tem exporter Prometheus configurado nesta versão.
- As métricas específicas de SQL do MariaDB são responsabilidade do Zabbix; não há job Prometheus direto para consultas SQL do banco.
- O dashboard atual utiliza métricas de aplicação e de containers; o datasource Zabbix está provisionado separadamente.
- O autoscaler depende de séries de requisições por serviço; se a série não existir ou não tiver amostras, ele registra o problema e pula a decisão em vez de assumir carga zero.

## Dashboard do Grafana

O provisionamento está em **monitoring/grafana/provisioning**. O provider lê arquivos de **monitoring/grafana/provisioning/dashboards/json**, em uma pasta do Grafana chamada **Banco Aurora**.

Dashboards provisionados automaticamente no início do container (pasta **Banco Aurora**, sem upload manual):

- **Banco Aurora — Visão Geral (v0.1)**: `monitoring/grafana/provisioning/dashboards/json/overview.json` — 9 painéis (existente).
- **Banco Aurora — Disponibilidade dos Serviços**: `monitoring/grafana/provisioning/dashboards/json/disponibilidade-servicos.json` — 10 painéis, obtidos de `Alisson/Monitoramento/Disponibilidade-dos-Servicos`.
- **Banco Aurora — Transações Bancárias**: `monitoring/grafana/provisioning/dashboards/json/transacoes-bancarias.json` — 8 painéis, obtidos de `Alisson/Monitoramento/Transacoes-Bancarias`.

Os dois novos dashboards são **Grafana v13 Dashboard V2 resources**. Foram preservados os layouts, títulos, painéis e configurações originais; removidos metadados do servidor de origem; e normalizados os nomes de datasource `Prometheus`/`Loki` para corresponder a `datasources.yml`. O painel de Transações foi configurado para atualizar a cada 15 segundos. **Não** há dependência de um Grafana Operator, importação manual ou de um serviço extra. Os dashboards são arquivos versionados, carregados pelo provider em `dashboards.yml` automaticamente.

**Primeiro start (após copiar/configurar infra/.env)**: `docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build`. Grafana já monta todo o diretório `monitoring/grafana/provisioning` em `/etc/grafana/provisioning:ro`. A cada 30 segundos o provider também relê os arquivos. Navegue até `http://127.0.0.1:3001` → Dashboards → pasta Banco Aurora.

**Comprovação do import automático**: `python3 scripts/validate-grafana-provisioning.py` verifica arquivos, 27 painéis, UIDs e dependências sem iniciar Docker. Com a stack ativa, `GRAFANA_ADMIN_PASSWORD=... python3 scripts/check-grafana-dashboards.py` consulta a API do Grafana para confirmar a importação dos três dashboards. A CI executa as duas verificações (estática e com container iniciado). A senha real deve vir do seu ambiente `infra/.env`, nunca de um commit.

**Atenção sobre dados:** o carregamento dos dashboards não cria métricas históricas. Contadores de transações e pagamentos podem não possuir séries até que operações de laboratório sejam realizadas. A coleta atual por alvo estático do Prometheus não garante visibilidade de todas as réplicas. Ainda não há dashboard Zabbix dedicado, mas a fonte Zabbix continua provisionada.

- Datasource principal dos dashboards: Prometheus.
- Painéis de logs usam Loki.
- Os painéis mostram disponibilidade, serviços monitorados, taxa de transferências com sucesso, logins malsucedidos, requisições por serviço, duração média das requisições de accounts-api, CPU/memória de containers e logs recentes.
- O datasource Zabbix é provisionado, mas não há painel Zabbix dedicado incluído neste dashboard.

O dashboard é carregado por provisionamento a partir de arquivo; suas consultas estão versionadas no Git. Se você editar o dashboard na interface do Grafana, a alteração pode ser substituída pelo JSON do repositório. Para persistir uma mudança, atualize o JSON correspondente no diretório de provisionamento e deixe a CI validar o arquivo.

### Datasources provisionados

Arquivo: **monitoring/grafana/provisioning/datasources/datasources.yml**.

| Nome | UID | Endpoint visto pelo container Grafana |
|---|---|---|
| Prometheus | prometheus | http://prometheus:9090 |
| Loki | loki | http://loki:3100 |
| Zabbix | zabbix | http://zabbix-web:8080/api_jsonrpc.php |

A configuração também provisiona o plugin Zabbix em **monitoring/grafana/provisioning/plugins/zabbix.yml**. A senha de **grafana_reader** chega por variável de ambiente e é armazenada na configuração segura de datasource; não a escreva em painéis, queries ou commits.

## Alertas e Alertmanager

Regras declaradas em **monitoring/prometheus/alert-rules.yml**:

| Alerta | Condição resumida | Persistência antes de disparar | Severidade |
|---|---|---|---|
| ServicoIndisponivel | up=0 para frontend, auth-service, accounts-api ou payments-service | 30 segundos | critical |
| TaxaDeErroAltaTransferencias | proporção de transferências com status failed acima de 20% numa janela de 5 minutos | 2 minutos | warning |
| PicoDeAutenticacoesMalsucedidas | taxa de falhas de login acima de 0,5 evento/s numa janela de 5 minutos | 1 minuto | warning |
| ContainerAltoUsoCPU | consumo de CPU agregado do container acima de 0,9 CPU por 5 minutos, para os containers selecionados pela regra | 5 minutos | warning |

Os nomes, seletores e limiares devem continuar alinhados com os jobs e labels reais. A regra de CPU e os painéis de CPU/memória foram atualizados para usar os nomes atuais dos containers Compose, em vez do padrão antigo **bank_...**.

Configuração do Alertmanager: **monitoring/alertmanager/alertmanager.yml**.

- Agrupa por nome do alerta e severidade.
- Espera 10 s para formar o primeiro grupo; intervalo entre grupos de 30 s; repetição configurada em 1 h.
- Possui regra de inibição para evitar alertas warning com o mesmo alertname quando existe um alerta critical correspondente.
- **Não há integração de notificação externa configurada** (SMTP, Slack, webhook, PagerDuty etc.). Portanto, não espere e-mail ou mensagem externa. Consulte o estado dos alertas no Prometheus e no Alertmanager.

A condição up=0 só existe quando o Prometheus mantém a série do alvo e detecta falha de scrape; se um job ou alvo foi removido da configuração, a série pode simplesmente deixar de existir. Use também a página **/targets** para diferenciar alvos desaparecidos de alvos DOWN.

## Logs com Alloy e Loki

Arquivos:

- **logging/alloy/config.alloy** — descoberta Docker, normalização dos labels e encaminhamento.
- **logging/loki/loki-config.yml** — servidor, armazenamento local, esquema e limites.
- **monitoring/grafana/provisioning/datasources/datasources.yml** — datasource Loki do Grafana.

### Fluxo

1. Alloy descobre containers Docker a cada 5 segundos usando a API/socket Docker.
2. Os logs recebem o label **job="containers"** e labels como **container** e **stream**.
3. Alloy envia lotes para **http://loki:3100/loki/api/v1/push**.
4. Grafana consulta Loki por meio do datasource de UID **loki**.

A configuração atual não transforma todos os logs em métricas e não substitui uma política de auditoria durável. O Compose limita os logs locais do Docker a **10 MB × 3 arquivos por container**, com compressão, mantendo o driver `json-file` para compatibilidade com a API consumida pelo Alloy. No Loki, o Compactor aplica retenção global de **7 dias (`168h`)**, com `delete_request_store: filesystem`; os índices TSDB usam período de 24 horas e o volume persistente `loki_data` também guarda os marcadores de exclusão. A exclusão é assíncrona e não é imediata: o intervalo de compactação é 10 minutos e há atraso de exclusão de 2 horas. Essa retenção limita o histórico de logs de operação; não deve ser usada como trilha de auditoria legal ou financeira. A política é aplicada pelo Compactor aos dados gerenciados após a configuração e não recupera logs já eliminados.

### Consultas LogQL úteis

~~~logql
{job="containers"}
~~~

~~~logql
{job="containers"} |= "error"
~~~

~~~logql
{job="containers", container=~".*-(accounts-api|auth-service|payments-service)-[0-9]+"}
~~~

Os containers do projeto registram eventos JSON em stdout/stderr quando a implementação do serviço assim define. Nem toda linha necessariamente é JSON ou contém o mesmo conjunto de campos.

## Monitoramento MariaDB com Zabbix

O detalhe específico do componente está em **monitoring/zabbix/README.md**. Resumo operacional:

| Componente | Função |
|---|---|
| zabbix-db | PostgreSQL 16 separado para configuração e histórico Zabbix; volume zabbix_db_data. |
| zabbix-server | Servidor Zabbix 7.4.16 na rede interna zabbix_net. |
| zabbix-web | Interface e API na porta local 8082; também conectado à rede de observabilidade para integração com Grafana. |
| zabbix-agent2 | Agent 2 7.4.16, conectado a zabbix_net e data_net, sem porta publicada no host. |
| `db/mariadb/003_zabbix_monitor.sh` | Cria o usuário MariaDB `zbx_monitor` na inicialização de um volume novo. |
| zabbix-bootstrap | Importa o template, cria/atualiza host e usuário de leitura do Grafana via API. |

Host técnico: **bank-db-mariadb**. Nome visível: **Banco Aurora - MariaDB**. Template oficial: **MySQL by Zabbix agent 2**, com suporte MariaDB, importado de [Zabbix release/7.4](https://github.com/zabbix/zabbix/blob/release/7.4/templates/db/mysql_agent2/template_db_mysql_agent2.yaml).

O template fornece, conforme os itens suportados, monitoramento de conexões, estado do servidor, consultas, tabelas temporárias, métricas InnoDB e descoberta de bancos. A presença de template não implica que todos os itens recebam valores; confira os itens suportados no Agent 2.

### Segredos necessários

O arquivo local **infra/.env** deve conter quatro segredos Zabbix distintos:

- **ZABBIX_DB_PASSWORD** — senha do PostgreSQL dedicado ao Zabbix.
- **ZABBIX_ADMIN_PASSWORD** — senha administrativa da interface/API Zabbix.
- **ZABBIX_GRAFANA_PASSWORD** — senha de **grafana_reader**, usada pelo datasource do Grafana.
- **ZABBIX_MARIADB_MONITOR_PASSWORD** — senha do usuário de monitoramento MariaDB **zbx_monitor**.

Gere valores aleatórios independentes, por exemplo com **openssl rand -hex 32**. Nunca commite ou compartilhe **infra/.env**. Alterar uma variável de senha não altera necessariamente a senha persistida em um banco já inicializado; coordene rotação de segredo com a credencial armazenada e com o provisionamento.

### Inicialização do Zabbix

~~~bash
cd ~/Projects/CJ-PROJECT

docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps -a
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=100 zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap grafana
~~~

O bootstrap do host/template é um job de execução única; o usuário MariaDB é criado pelo script de inicialização do banco. **Exited (0)** é o resultado esperado desses dois serviços; isso não representa falha. Se terminarem com código diferente de zero, leia seus logs.

### Validar o datasource Zabbix no Grafana

~~~bash
cd ~/Projects/CJ-PROJECT
set -a
. infra/.env
set +a

curl -sS --max-time 20 \
  -u "$GRAFANA_ADMIN_USER:$GRAFANA_ADMIN_PASSWORD" \
  -w '\nHTTP %{http_code}\n' \
  http://127.0.0.1:3001/api/datasources/uid/zabbix/health
~~~

O resultado esperado da API é HTTP 200 com status **OK**. Não imprima nem compartilhe o conteúdo de **infra/.env**.

Para confirmar coleta real, abra Zabbix → Data collection → Hosts (o nome do menu varia pela versão), localize **Banco Aurora - MariaDB** e confira se os itens habilitados recebem valores recentes. Datasource saudável significa que Grafana autentica na API do Zabbix; não prova, sozinho, que todos os itens MariaDB já estão coletando.

## Autoscaler opcional

O autoscaler está no perfil Compose **autoscaling** e permanece desativado por padrão.

- Lê bank_http_requests_total no Prometheus e calcula RPS por réplica.
- Intervalo padrão: 20 segundos.
- Limiares padrão: escala +1 quando RPS por réplica excede 5; escala -1 quando fica abaixo de 1.
- Serviços e limites declarados atualmente no Compose: accounts-api 2–6, auth-service 2–4, payments-service 1–3 e frontend 2–4.
- Consulta o número real de containers via docker compose ps.
- Escala por meio de docker compose up -d --scale ... --no-recreate.
- **Não constrói nem reconstrói imagens.** Construa as imagens antes de ativá-lo.

Ativar significa dar ao processo acesso ao socket Docker do host, privilégio que na prática oferece controle amplo sobre o daemon. Use somente em laboratório e conscientemente.

~~~bash
cd ~/Projects/CJ-PROJECT
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml --profile autoscaling up -d --build
~~~

Guia detalhado: [apps/autoscaler/README.md](../apps/autoscaler/README.md).

## Inicialização e operação

Execute a partir da raiz do repositório. Se a instalação já existe, mantenha o mesmo arquivo **infra/.env** e não remova volumes.

### Verificar a configuração e subir a stack

~~~bash
cd ~/Projects/CJ-PROJECT

sudo docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps -a
~~~

### Ver logs dos serviços de observabilidade

~~~bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=150 prometheus grafana alertmanager node-exporter cadvisor loki alloy
~~~

### Ver logs do Zabbix

~~~bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=150 zabbix-db zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap
~~~

### Parar sem apagar os dados

~~~bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml down
~~~

Esse comando remove containers e redes da stack, mas preserva os volumes nomeados. **Não use down -v como rotina de reinicialização:** isso apaga o banco da aplicação, o banco do Zabbix, o histórico do Prometheus, dados do Grafana e armazenamento do Loki.

## Verificação e testes

### Verificação rápida

~~~bash
cd ~/Projects/CJ-PROJECT

sudo docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps
bash scripts/test-firewall.sh
bash scripts/test-network.sh
~~~

- **scripts/test-firewall.sh** verifica o health do firewall, o frontend, bloqueio de /metrics, bloqueio de métricas de autenticação, acesso a /.env e rejeição de TRACE.
- **scripts/test-network.sh** verifica redes, sub-redes/gateways, redes internas, associação de serviços e rotas HTTP por meio de containers de teste efêmeros. Também emite um marcador em um container de prova e exige encontrá-lo na API do Loki, validando a entrega real Alloy → Loki. Pode baixar a imagem de teste curlimages/curl:8.10.1 se ela não estiver local.
- O workflow de GitHub Actions valida Compose, sintaxe do Nginx/Alloy, backend com MariaDB temporário, sintaxe estática, configuração YAML e smoke tests da stack, incluindo o health do datasource Zabbix no Grafana.
- Para uma checagem extensa local, use também **scripts/validate-extreme.sh** se essa versão do script estiver presente no seu clone. Ela é um diagnóstico local, não substitui a CI nem garante a ausência de todos os riscos de segurança.

A CI roda em ambiente descartável e **não** prova que a coleta está funcionando no computador de desenvolvimento depois de cada alteração. Confirme localmente os targets, o health do datasource e os itens recentes do host MariaDB.

## Diagnóstico de falhas

### Grafana não abre

~~~bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps -a grafana prometheus loki zabbix-bootstrap
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=150 grafana
~~~

Confirme a porta 3001, o healthcheck do container e se zabbix-bootstrap terminou com código zero quando se trata de uma primeira inicialização.

### Prometheus tem targets DOWN

~~~bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=100 prometheus
~~~

Abra **http://127.0.0.1:9090/targets** e veja o erro de scrape. Confirme que o container do serviço está saudável, que o job/path corresponde ao endpoint /metrics e que os serviços compartilham a rede necessária. Métricas de aplicação devem ser consultadas internamente, não pela rota pública do firewall.

### Loki não recebe logs

~~~bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=150 alloy loki
~~~

Confirme a descoberta Docker em Alloy, a escrita para **http://loki:3100/loki/api/v1/push**, a saúde de Loki e a conexão na rede observability_net. O datasource Loki usa o UID **loki**.

### Datasource Zabbix não fica saudável

~~~bash
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=200 zabbix-db zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap grafana
~~~

Verifique credenciais, API web, zabbix-bootstrap com saída zero, plugin provisionado e o usuário grafana_reader. Se o volume Zabbix já existia e a senha administrativa foi alterada fora da configuração atual, alinhe ZABBIX_ADMIN_PASSWORD à credencial real; não apague o volume para tentar contornar autenticação.

### Zabbix abre, mas faltam valores do MariaDB

Confira o host **Banco Aurora - MariaDB**, o template, estado do Agent 2, conectividade do Agent 2 com `db:3306` e as credenciais/macro `{$MYSQL.*}` do template MySQL/MariaDB. Aguarde pelo menos alguns intervalos de coleta após o bootstrap. Itens sem suporte podem indicar problema no plugin, credencial, grants ou uma métrica que não existe nessa instalação do MariaDB.

## Segurança, retenção e limites conhecidos

- **Loopback:** Prometheus, Grafana, Alertmanager, cAdvisor, node-exporter, Loki, Zabbix Web e a porta de desenvolvimento do MariaDB são publicados em 127.0.0.1.
- **Segredos:** infra/.env não deve ser versionado. Use senhas fortes, independentes e não inclua credenciais em logs, screenshots, issues ou documentação.
- **Docker socket:** Alloy monta o socket Docker para descobrir logs. Mesmo quando o bind mount está marcado como read-only, isso não equivale a uma API Docker com permissões read-only. Trate o acesso ao socket como acesso privilegiado. O autoscaler, quando ativado, também tem controle amplo sobre o daemon.
- **Loki:** auth_enabled está como false, com armazenamento em filesystem, replicação 1 e ring em memória. A retenção global de 7 dias é aplicada pelo Compactor. Adequado à configuração local deste MVP, não a uma implantação multi-tenant ou distribuída exposta à rede.
- **Alertas:** não há email, Slack, PagerDuty ou webhook externo configurado.
- **Nginx:** métricas de firewall/gateway não têm exporter Prometheus neste MVP.
- **Banco:** MariaDB da aplicação é instância única; Zabbix não fornece replicação, backup automático nem failover do banco.
- **Zabbix:** o papel zbx_monitor deve permanecer de leitura/monitoramento; o Server fica separado de data_net.
- **Grafana:** a configuração do plugin e datasources é provisionada em arquivos; não existe dashboard Zabbix dedicado. O dashboard geral existente consome Prometheus e Loki.
- **Retenção:** Prometheus declara retenção de 15 dias; Loki declara retenção de 7 dias (`168h`) pelo Compactor. O volume `loki_data` continua sujeito à capacidade de disco disponível; monitore seu crescimento e mantenha espaço livre para a janela de atraso e compactação.
- **Sem garantia de produção:** este conjunto é um MVP de laboratório; não oferece por si só HA do monitoramento, alertas externos, armazenamento remoto, gestão central de segredos, SLOs completos ou controle de acesso de nível produção.

## Mapa dos arquivos

| Arquivo | Responsabilidade |
|---|---|
| **infra/docker-compose.yml** | Serviços, versões, volumes, redes, portas, healthchecks e retenção Prometheus. |
| **monitoring/prometheus/prometheus.yml** | Scrape jobs, intervalos e destino Alertmanager. |
| **monitoring/prometheus/alert-rules.yml** | Regras e limiares de alerta. |
| **monitoring/alertmanager/alertmanager.yml** | Agrupamento, inibição e receiver atual sem integração externa. |
| **monitoring/grafana/provisioning/datasources/datasources.yml** | Datasources Prometheus, Loki e Zabbix. |
| **monitoring/grafana/provisioning/plugins/zabbix.yml** | Ativação do plugin Zabbix. |
| **monitoring/grafana/provisioning/dashboards/dashboards.yml** | Provider de dashboards por arquivo. |
| **monitoring/grafana/provisioning/dashboards/json/overview.json** | Dashboard geral provisionado. |
| **monitoring/zabbix/README.md** | Guia dedicado da integração Zabbix. |
| **monitoring/zabbix/bootstrap.py** | Provisionamento idempotente via API do Zabbix. |
| **monitoring/zabbix/templates/template_db_mysql_agent2.yaml** | Template oficial MySQL/MariaDB by Zabbix Agent 2. |
| **monitoring/zabbix/bootstrap.py** | Provisionamento idempotente do host MariaDB e do datasource Zabbix. |
| **logging/alloy/config.alloy** | Descoberta Docker e envio de logs para Loki. |
| **logging/loki/loki-config.yml** | Configuração do armazenamento e serviço Loki. |
| **apps/autoscaler/README.md** | Funcionamento, limiares e riscos do autoscaler. |
| **scripts/test-network.sh** | Validação de topologia, isolamento e roteamento. |
| **scripts/test-firewall.sh** | Testes de segurança da borda HTTP. |
| **.github/workflows/ci.yml** | Validação automatizada e smoke tests de CI. |
