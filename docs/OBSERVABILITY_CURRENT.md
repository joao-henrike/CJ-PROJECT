# CJ Bank — observabilidade implementada

> Componentes efetivamente **declarados** em `infra/docker-compose.yml`; disponibilidade de cada UI/target exige execução local.

## Pipelines e responsabilidades

```text
Frontend + Auth + Accounts + Payments --/metrics--> Prometheus --rules--> Alertmanager
node-exporter + cAdvisor -------------------------^                      (sem receptor externo)
Docker container stdout/stderr --> Alloy (Docker socket) --> Loki --> Grafana
                                                                     ^      ^
                                                       Prometheus ---'      |
Zabbix Agent 2 --TCP:3306--> MariaDB                         Zabbix Web/API--'
       ^                                                    ^
Zabbix Server <---------------- zabbix_net -----------------'      zabbix-db (PostgreSQL)
```

| Componente | Configuração / imagem | Responsabilidade |
| --- | --- | --- |
| Prometheus | `monitoring/prometheus/prometheus.yml`, `prom/prometheus:v3.13.5` | HTTP/infra metrics + regras |
| Alertmanager | `monitoring/alertmanager/alertmanager.yml`, `prom/alertmanager:v0.34.1` | Recebe e agrupa alertas |
| Grafana | `monitoring/grafana/provisioning/**`, `grafana/grafana:13.2.4` | Dashboards e fontes |
| Loki | `logging/loki/loki-config.yml`, `grafana/loki:3.7.8` | Logs locais agregados |
| Alloy | `logging/alloy/config.alloy`, `grafana/alloy:v1.21.3` | Descobre logs Docker e envia ao Loki |
| node-exporter | `prom/node-exporter:v1.12.1` | Métricas do host |
| cAdvisor | `ghcr.io/google/cadvisor:v0.60.6` | Métricas dos containers |
| Zabbix Server | `zabbix/zabbix-server-pgsql:alpine-7.4.16` | Motor de monitoramento |
| Zabbix Web | `zabbix/zabbix-web-nginx-pgsql:alpine-7.4.16` | Console/API para Grafana |
| Zabbix Agent 2 | `zabbix/zabbix-agent2:alpine-7.4.16` | Métricas MariaDB |
| Zabbix DB | `postgres:16-alpine` | Histórico e configuração Zabbix |

## Scrape atual e métricas

Targets Prometheus: `prometheus:9090`, `node-exporter:9100`, `cadvisor:8080`, `frontend:3000/metrics`, `auth-service:3000/metrics`, `accounts-api:3000/metrics`, `payments-service:3000/metrics`. O collector de HTTP emite `bank_http_requests_total` e histograma de duração; auth e transferência possuem contadores de negócio.

**Coleta por réplica:** os quatro serviços de aplicação usam `dns_sd_configs` (A records no DNS do Compose, atualização a cada 15s), com um alvo `instance` por IP descoberto. As regras `ServicoComReplicasDegradadas` e `Alvos*Ausentes` detectam capacidade abaixo de duas réplicas e ausência de discovery. Verifique os alvos em `/targets`; isso ainda não comprova failover de host/banco.

**Lacuna de gateway:** `apps/gateway/nginx.conf` não exporta métricas Prometheus via exporter nativo. Dashboards e alertas representam somente o que é coletado.

## Regras de alerta existentes

`monitoring/prometheus/alert-rules.yml`:
- `ServicoIndisponivel`: target de frontend/auth/accounts/payments com `up == 0` por 30s.
- `TaxaDeErroAltaTransferencias`: falhas/total acima de 20% por 2 minutos (janela de 5 min).
- `PicoDeAutenticacoesMalsucedidas`: `rate(bank_login_attempts_total{result="failure"}[5m]) > 0.5`.
- `ContainerAltoUsoCPU`: CPU de containers selecionados acima de 0.9 núcleo por 5 minutos.

**Atenção:** divisão por zero em taxa de transferência sem tráfego pode não gerar alerta. A ausência total de séries da aplicação é coberta por alertas `Alvos*Ausentes`. `Alertmanager` usa um receiver de demonstração sem envio externo por padrão; o webhook MITRE exige o overlay e um token local.

## Logs e dashboard

`alloy` usa `discovery.docker` com o socket do Docker para coletar logs stdout/stderr; `loki.write` envia para `http://loki:3100/loki/api/v1/push`. Logs locais usam rotação `json-file` com 10MB × 3 arquivos/container, `compress=true`. Loki possui retenção declarada de **7 dias** no arquivo de configuração.

Grafana provisiona os datasources Prometheus, Loki e Zabbix (`alexanderzobnin-zabbix-datasource`) e três dashboards: `overview.json` (9 painéis), `disponibilidade-servicos.json` (10) e `transacoes-bancarias.json` (8), todos em `monitoring/grafana/provisioning/dashboards/json/`. Os dois últimos foram integrados da pasta `Monitoramento` da branch `Alisson` em formato Grafana v13 V2, com datasources ajustados. Há datasource Zabbix, mas **não** dashboard Zabbix dedicado.

Para Zabbix, o agente acessa MariaDB com `zbx_monitor` em `data_net`, e o Server consulta o agente pela `zabbix_net`. O PostgreSQL de Zabbix não armazena a tabela `transactions`.

## Checklist de diagnóstico

```bash
docker compose --env-file infra/.env -f infra/docker-compose.yml ps
curl -fsS http://127.0.0.1:9090/api/v1/targets
curl -fsS http://127.0.0.1:9090/api/v1/rules
curl -fsS http://127.0.0.1:3100/ready
```

Conferir targets por instância, erro de scrape, alertas efetivamente disparados, permissões do datasource Zabbix, saúde das URLs e volume/retention do Loki. Não considere disponibilidade comprovada apenas por arquivos de configuração. Consulte [runbook](OPERATIONS_RUNBOOK.md) e os guias existentes [monitoring](../monitoring/README.md) / [Zabbix](../monitoring/zabbix/README.md).
