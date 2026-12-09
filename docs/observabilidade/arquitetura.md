# CJ Bank — observabilidade implementada

> Revisão de navegação: este inventário preserva o conteúdo datado de origem. O estado declarado mais recente (5 dashboards, 42 painéis e coleta DNS por réplica) está no [catálogo atual de dashboards](dashboards/README.md) e [Prometheus](prometheus.md). Não confundir configuração com coleta comprovada.

> Componentes efetivamente **declarados** em `infra/docker-compose.yml`; disponibilidade de cada UI/target exige execução local. **Atualização 14/11/2026:** a borda web HTTPS local usa `https://cjbank.com` na porta 443; observabilidade mantém portas próprias, locais, não publicadas pelo `tls-edge`. Veja [guia HTTPS](../HTTPS_LOCAL_CJBANK.md).

## Estado observado no laboratório durante a configuração HTTPS

O operador relatou `grafana` em `Started/Running` e `zabbix-bootstrap` com `Zabbix bootstrap completed: MariaDB template/host and Grafana read-only user are ready`. Isso comprova aquele bootstrap local, **não** a saúde de cada datasource/painel em uma sessão nova.

Houve falha anterior `host.update ... Interface is linked to item "Size of database banco_aurora"`. A correção **aplicada localmente** retirou `interfaces` somente de `host.update` e preservou `host.create`; a `main` consultada em 14/11 ainda possuía `"interfaces": interfaces` no `host.update`. A diferença exige reconciliação no código antes de declarar esse bug corrigido no repositório.

Com o perfil HTTPS, use logs da mesma composição, sem reiniciar banco/volumes:

```bash
cd ~/Projects/CJ-PROJECT
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml \
  logs -f --tail=50 tls-edge firewall gateway frontend auth-service zabbix-bootstrap grafana
```

A URL principal `https://cjbank.com` é só a entrada do **frontend** no Debian; não significa que Grafana/Prometheus/Zabbix tenham migrado para esse hostname/HTTPS. Para validá-los, use seus próprios healthchecks e endpoints locais definidos abaixo. Ver [validação central](../VALIDATION_MATRIX.md).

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

**Lacuna de réplica:** o job atual declara um hostname por serviço em `static_configs`; mesmo quando DNS lista vários IPs, isso não demonstra scraping individual por instância. Não apresentar painel com `up=1` como confirmação de saúde de todas as réplicas. Existe PR para descoberta de réplicas, não assumido como já presente na `main`.

**Lacuna de gateway:** `apps/gateway/nginx.conf` não exporta métricas Prometheus via exporter nativo. Dashboards e alertas representam somente o que é coletado.

## Regras de alerta existentes

`monitoring/prometheus/alert-rules.yml`:
- `ServicoIndisponivel`: target de frontend/auth/accounts/payments com `up == 0` por 30s.
- `TaxaDeErroAltaTransferencias`: falhas/total acima de 20% por 2 minutos (janela de 5 min).
- `PicoDeAutenticacoesMalsucedidas`: `rate(bank_login_attempts_total{result="failure"}[5m]) > 0.5`.
- `ContainerAltoUsoCPU`: CPU de containers selecionados acima de 0.9 núcleo por 5 minutos.

**Atenção:** divisão por zero em taxa de transferência sem tráfego pode não gerar alerta; e targets não descobertos não são avaliados. `Alertmanager` usa um receiver de demonstração sem envio externo de e-mail/webhook.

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

Conferir targets por instância, erro de scrape, alertas efetivamente disparados, permissões do datasource Zabbix, saúde das URLs e volume/retention do Loki. Não considere disponibilidade comprovada apenas por arquivos de configuração. Consulte [runbook](../operacao/manual-operacional.md) e os guias existentes [monitoring](../../monitoring/README.md) / [Zabbix](../../monitoring/zabbix/README.md).


## SIEM/XDR — Wazuh (perfil opcional)

A branch de integração adiciona Wazuh 4.14.11 em três containers: Manager, Indexer e Dashboard. O overlay infra/docker-compose.siem.yml usa apenas observability_net; não conecta o SIEM ao plano transacional nem monta o Docker socket. O Dashboard usa 127.0.0.1:5602 para não conflitar com tls-edge na 443. O Manager publica 1514/1515 somente em loopback para o agente do host.

Fluxo de segurança: Wazuh Agent no host → Wazuh Manager → Wazuh Indexer → Wazuh Dashboard. Em paralelo, Alloy continua encaminhando os mesmos logs Docker ao Loki. Grafana recebe um datasource OpenSearch somente leitura para os índices wazuh-alerts-4.x-*; cAdvisor/Prometheus seguem coletando métricas dos containers.

O SIEM é opcional devido ao consumo do Indexer. Inicialização, requisitos, agente do host e validação estão em [SIEM Wazuh](siem-wazuh.md). A presença dos serviços/configurações no repositório não comprova coleta de eventos no host: o agente precisa ser instalado/enrolado e o fluxo testado.
