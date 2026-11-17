# CJ-PROJECT — observabilidade, dashboards, alertas, Zabbix e MITRE na main

> Revisão de navegação: este inventário preserva o conteúdo datado de origem. O estado declarado mais recente (5 dashboards, 42 painéis e coleta DNS por réplica) está no [catálogo atual de dashboards](dashboards/README.md) e [Prometheus](prometheus.md). Não confundir configuração com coleta comprovada.

> Auditoria das configurações do repositório em 16/11/2026. **Declarado ≠ funcional no runtime**: os dashboards JSON e mapeamentos MITRE não provam consultas válidas nem alertas entregues. Cheque a stack e APIs reais com os scripts existentes.

## 1. Fluxo de telemetria e versões

1. `frontend` Express e as três APIs FastAPI fornecem `GET /metrics`; Prometheus `v3.13.5` consulta endpoints estáticos a cada **15 segundos**. Node Exporter `v1.12.1` mede host e cAdvisor `v0.60.6` mede contêineres.
2. Prometheus mantém dados por `15d`, avalia alertas também a cada `15s` e entrega alertas ao Alertmanager `v0.34.1` via `alertmanager:9093`.
3. Docker com driver `json-file` escreve logs; Alloy `v1.21.3` lê `/var/lib/docker/containers/*/*-json.log`, filtra `compose_project` presente e envia registros para Loki `3.7.8`. Loki usa `schema v13` e retenção declarada de `168h`.
4. Grafana `13.2.4` acessa Prometheus, Loki e Zabbix `7.4.16`; plugin Zabbix declarado `alexanderzobnin-zabbix-app@6.10.1`; Provisioning em `/etc/grafana/provisioning` com refresh de dashboards `30s`.
5. Zabbix Agent 2 7.4.16 acessa o MariaDB com credencial `zbx_monitor`; o servidor Zabbix usa PostgreSQL 16 próprio. Bootstrap configura host/template e `grafana_reader`.
6. MITRE receiver separado é FastAPI Python 3.12 com dependências **sem pins**; base STIX Enterprise 19.2 e mapeamentos são evidências declarativas, não detecção de invasão.

## 2. Prometheus — todos os scrape jobs

| Job | Fonte de configuração | Observações |
| --- | --- | --- |
| `prometheus` | [`prometheus.yml`](../../monitoring/prometheus/prometheus.yml) | DNS/target no YAML; static_configs não garante scrape de cada réplica |
| `node-exporter` | [`prometheus.yml`](../../monitoring/prometheus/prometheus.yml) | DNS/target no YAML; static_configs não garante scrape de cada réplica |
| `cadvisor` | [`prometheus.yml`](../../monitoring/prometheus/prometheus.yml) | DNS/target no YAML; static_configs não garante scrape de cada réplica |
| `frontend` | [`prometheus.yml`](../../monitoring/prometheus/prometheus.yml) | DNS/target no YAML; static_configs não garante scrape de cada réplica |
| `auth-service` | [`prometheus.yml`](../../monitoring/prometheus/prometheus.yml) | DNS/target no YAML; static_configs não garante scrape de cada réplica |
| `accounts-api` | [`prometheus.yml`](../../monitoring/prometheus/prometheus.yml) | DNS/target no YAML; static_configs não garante scrape de cada réplica |
| `payments-service` | [`prometheus.yml`](../../monitoring/prometheus/prometheus.yml) | DNS/target no YAML; static_configs não garante scrape de cada réplica |

**Limitação de coleta:** não existe exporter para gateway Nginx na configuração; um alvo DNS de serviço pode representar apenas parte das réplicas. Confirme séries/labels reais em `/targets` e no explorador PromQL.

## 3. Regras de alerta — nome, condição e temporização

| Alerta | Grupo/condição PromQL no arquivo | `for` | Severity |
| --- | --- | --- |
| `ServicoIndisponivel` | `up{job=~"frontend/auth-service/accounts-api/payments-service"} == 0` (ver fonte para multiline) | `30s` | critical |
| `ServidorIndisponivel` | `up{job="node-exporter"} == 0` (ver fonte para multiline) | `30s` | critical |
| `TaxaDeErroAltaTransferencias` | `(sum(rate(bank_transfers_total{status="failed"}[5m])) / sum(rate(bank_transfers_total[5m]))) > 0.2` (ver fonte para multiline) | `2m` | warning |
| `PicoDeAutenticacoesMalsucedidas` | `sum(rate(bank_login_attempts_total{result="failure"}[5m])) > 0.5` (ver fonte para multiline) | `1m` | warning |
| `TaxaDeErrosHTTPAlta` | `/` (ver fonte para multiline) | `2m` | warning |
| `AltaLatenciaAPI` | `/` (ver fonte para multiline) | `5m` | warning |
| `ContainerAltoUsoCPU` | `sum by (name) (rate(container_cpu_usage_seconds_total{name=~".*-(firewall/gateway/gateway-standby/frontend/auth-service/accounts-api/payment` (ver fonte para multiline) | `5m` | warning |

Fonte de regras: [`monitoring/prometheus/alert-rules.yml`](../../monitoring/prometheus/alert-rules.yml). Alertmanager: `group_by=[alertname,severity]`, `group_wait=10s`, `group_interval=30s`, `repeat_interval=1h`, receiver `default-log` sem notificação externa, e rota `mitre-correlator` com `continue: true`. O receiver MITRE e arquivo de token **não fazem parte do Compose base**, exigem overlay separado.

## 4. Grafana — todos os dashboards e painéis versionados

### [`monitoring/grafana/provisioning/dashboards/json/overview.json`](../../monitoring/grafana/provisioning/dashboards/json/overview.json)

- Formato: `schema legado`; título: **Banco Aurora — Visao Geral (v0.1)**; painéis definidos: **9**.

| Painel | Tipo de visualização | Consulta PromQL/LogQL declarada (quando encontrada) |
| --- | --- | --- |
| Disponibilidade dos canais digitais | `stat` | `avg(up{job=~"frontend/auth-service/accounts-api/payments-service"}) * 100` |
| Servicos no ar (up=1) | `stat` | `sum(up{job=~"frontend/auth-service/accounts-api/payments-service"})` |
| % de transferencias com sucesso (5m) | `stat` | `100 * sum(rate(bank_transfers_total{status="success"}[5m])) / sum(rate(bank_transfers_total[5m]))` |
| Taxa de logins malsucedidos (eventos/s, janela de 5 min) | `stat` | `sum(rate(bank_login_attempts_total{result="failure"}[5m]))` |
| Taxa de requisicoes por servico | `timeseries` | `sum by (servico) (rate(bank_http_requests_total[1m]))` |
| Tempo medio de resposta da API (accounts-api) | `timeseries` | `rate(bank_http_request_duration_seconds_sum{servico="accounts-api"}[5m]) / rate(bank_http_request_duration_seconds_count{servico="accounts-api"}[5m])` |
| CPU por conteiner | `timeseries` | `sum by (name) (rate(container_cpu_usage_seconds_total{name=~".*-(firewall/gateway/gateway-standby/frontend/auth-service/accounts-api/payments-service/load-generator/db/zabbix-db/zabbix-server/zabbix-web/zabbix-agent2/zabbix-bootstrap/zabbix-db-monitor-setup/prometheus/alertmanage` |
| Memoria por conteiner | `timeseries` | `container_memory_usage_bytes{name=~".*-(firewall/gateway/gateway-standby/frontend/auth-service/accounts-api/payments-service/load-generator/db/zabbix-db/zabbix-server/zabbix-web/zabbix-agent2/zabbix-bootstrap/zabbix-db-monitor-setup/prometheus/alertmanager/node-exporter/cadvisor/` |
| Logs recentes (containers descobertos pelo Alloy) | `logs` | `{job="containers"}` |

### [`monitoring/grafana/provisioning/dashboards/json/disponibilidade-servicos.json`](../../monitoring/grafana/provisioning/dashboards/json/disponibilidade-servicos.json)

- Formato: `dashboard.grafana.app/v2`; título: **Banco Aurora — Disponibilidade dos Serviços**; painéis definidos: **10**.

| Painel | Tipo de visualização | Consulta PromQL/LogQL declarada (quando encontrada) |
| --- | --- | --- |
| Disponibilidade dos canais digitais | `stat` | `avg(up{job=~"frontend/auth-service/accounts-api/payments-service"}) * 100` |
| Erros HTTP por Serviço (4xx/5xx) | `timeseries` | `sum by (job, status) (   rate(bank_http_request_duration_seconds_count{     job=~"auth-service/accounts-api/payments-service/frontend",     status=~"[45].."   }[5m]) )` |
| Servicos no ar (up=1) | `stat` | `sum(up{job=~"frontend/auth-service/accounts-api/payments-service"})` |
| % de transferências com sucesso (15m) | `stat` | `100 * (sum(rate(bank_transfers_total{status="success"}[15m])) or vector(0)) / sum(rate(bank_transfers_total[15m]))` |
| Taxa de logins malsucedidos (eventos/s, janela de 5 min) | `stat` | `sum(rate(bank_login_attempts_total{result="failure"}[5m]))` |
| Taxa de requisicoes por servico | `timeseries` | `sum by (servico) (rate(bank_http_requests_total[1m]))` |
| Tempo medio de resposta da API (accounts-api) | `timeseries` | `sum(rate(bank_http_request_duration_seconds_sum{servico="accounts-api"}[5m])) / sum(rate(bank_http_request_duration_seconds_count{servico="accounts-api"}[5m]))` |
| CPU por contêiner (% de um núcleo) | `timeseries` | `100 * sum by (name) (rate(container_cpu_usage_seconds_total{name=~".*-(firewall/gateway/gateway-standby/frontend/auth-service/accounts-api/payments-service/load-generator/db/zabbix-db/zabbix-server/zabbix-web/zabbix-agent2/zabbix-bootstrap/zabbix-db-monitor-setup/prometheus/alert` |
| Memoria por conteiner | `timeseries` | `container_memory_usage_bytes{name=~".*-(firewall/gateway/gateway-standby/frontend/auth-service/accounts-api/payments-service/load-generator/db/zabbix-db/zabbix-server/zabbix-web/zabbix-agent2/zabbix-bootstrap/zabbix-db-monitor-setup/prometheus/alertmanager/node-exporter/cadvisor/` |
| Logs recentes (containers descobertos pelo Alloy) | `logs` | `{job="containers"}` |

### [`monitoring/grafana/provisioning/dashboards/json/transacoes-bancarias.json`](../../monitoring/grafana/provisioning/dashboards/json/transacoes-bancarias.json)

- Formato: `dashboard.grafana.app/v2`; título: **Banco Aurora — Transações Bancárias**; painéis definidos: **8**.

| Painel | Tipo de visualização | Consulta PromQL/LogQL declarada (quando encontrada) |
| --- | --- | --- |
| Total de transferências | `stat` | `sum(bank_transfers_total)` |
| Transferências aprovadas | `stat` | `sum(bank_transfers_total{status="success"})` |
| Transferências rejeitadas | `stat` | `sum(bank_transfers_total{status="failed"})` |
| Total de pagamentos | `stat` | `sum(bank_payments_total)` |
| Pagamentos rejeitados | `stat` | `sum(bank_payments_total{status="failed"})` |
| Evolução das transferências | `timeseries` | `sum(increase(bank_transfers_total{status="success"}[5m]))` / `sum(increase(bank_transfers_total{status="failed"}[5m]))` |
| Evolução dos pagamentos | `timeseries` | `sum(increase(bank_payments_total{status="failed"}[5m]))` |
| Taxa de sucesso das transferências (%) | `timeseries` | `100 * sum(rate(bank_transfers_total{status="success"}[5m])) / sum(rate(bank_transfers_total[5m]))` |

**Total de painéis JSON identificados:** 27. O JSON `overview.json` é dashboard legado; `disponibilidade-servicos.json` e `transacoes-bancarias.json` usam `dashboard.grafana.app/v2` com objetos `spec.elements`. Eles podem exigir pipeline de importação compatível; **verificar no Grafana real** com [`scripts/validate-grafana-provisioning.py`](../../scripts/validate-grafana-provisioning.py) e [`scripts/check-grafana-dashboards.py`](../../scripts/check-grafana-dashboards.py). Não interpretar apenas arquivos presentes como dashboards carregados.

## 5. Zabbix — templates, integração e estado de suporte

- [`monitoring/zabbix/templates/template_db_mysql_agent2.yaml`](../../monitoring/zabbix/templates/template_db_mysql_agent2.yaml): template **MySQL by Zabbix agent 2**, schema de exportação Zabbix **7.4**, arquivo de 70636 caracteres. Carregado pelo bootstrap dedicado ao MariaDB.
- [`monitoring/zabbix/templates/template_db_postgresql_agent2.yaml`](../../monitoring/zabbix/templates/template_db_postgresql_agent2.yaml): template **PostgreSQL by Zabbix agent 2**, schema de exportação Zabbix **7.4**, arquivo de 102807 caracteres. Existe no repo, mas não há comprovação de importação automática no Compose principal.

**Provisionamento:** `monitoring/zabbix/bootstrap.py` chama JSON-RPC em `zabbix-web:8080/api_jsonrpc.php`, importa template, configura grupos/host `bank-db-mariadb` e usuário de leitura `grafana_reader`. DataSource Grafana tem `username: grafana_reader`, senha interpolada da variável protegida `ZABBIX_GRAFANA_PASSWORD`, `trends=true`, `trendsFrom=7d`, `trendsRange=4d`, `cacheTTL=1h`. Valide o plugin de data source e os itens/triggers reais em execução.

## 6. MITRE — associação de sinais às técnicas ATT&CK (provisório)

| Mapping | Sinal | ATT&CK | Confiança declarada |
| --- | --- | --- |
| MAP-001 | Falhas repetidas de autenticação | `T1110` | medium |
| MAP-002 | API indisponível | `T1499` | indirect |
| MAP-003 | Aumento de erros HTTP | `T1499` | low |
| MAP-004 | Alta latência HTTP | `T1499` | low |
| MAP-005 | Servidor indisponível | `T1489` | indirect |
| MAP-006 | Uso anormal de CPU em contêiner | `T1496` | low |
| MAP-007 | Uso anormal de memória em contêiner | `T1496` | low |
| MAP-008 | Falhas em aplicação pública | `T1190` | indirect |
| MAP-009 | Perda de disponibilidade de componente de monitoramento | `T1562.001` | indirect |
| MAP-010 | Indisponibilidade acompanhada de degradação de recursos | `T1499` | low |

O `monitoring/mitre/receiver/app.py` expõe `/health`, `/webhook/alertmanager` e `/webhook/zabbix`; exige um Bearer configurado em `MITRE_WEBHOOK_TOKEN` e grava JSONL no diretório output. O `compose.mitre.yml` exige a rede externa nomeada `cj-project-joaoh-local_observability_net`, um `.env` local e arquivo de token do Alertmanager; esses recursos não surgem automaticamente na stack base. O arquivo STIX `enterprise-attack-19.2.json` é grande (~54 MB) e está inventariado por SHA; **seu conteúdo integral não foi revisado linha por linha nesta rodada**. Sinais como indisponibilidade/CPU alta têm múltiplas causas e não confirmam atividade maliciosa.

## 7. Verificação operacional em ambiente real

```bash
cd ~/Projects/CJ-PROJECT
sudo docker compose --profile https --env-file infra/.env -f infra/docker-compose.yml -f infra/docker-compose.https.yml -f infra/docker-compose.security.yml ps
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/targets
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/rules
python3 scripts/validate-grafana-provisioning.py
# Validação com autenticação Grafana somente com env disponível localmente:
# python3 scripts/check-grafana-dashboards.py
```

**Não cole respostas completas de API que possam conter dados internos ou credenciais.** Para a cadeia Docker→Alloy→Loki, use `scripts/test-network.sh` no laboratório; verifique `compose_project` como label e ingestão no datasource Loki. Critérios de sucesso dependem de `up=1`, métricas recentes, testes de queries, Grafana importado, alertas alcançáveis e JSONL MITRE somente quando o overlay estiver ativo.

Referências: [Mapa de serviços](../referencia/catalogo-de-configuracoes.md), [Runbook](../operacao/manual-operacional.md), [Versões](../VERSOES_DEPENDENCIAS_MAIN.md), [Inventário de arquivos](../INVENTARIO_ARQUIVOS_MAIN.md).