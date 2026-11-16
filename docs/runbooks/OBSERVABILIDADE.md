# Runbook — observabilidade integrada

**Objetivo:** demonstrar coleta de métricas, logs, dashboards e alertas **reais do laboratório**, sem confundir containers ativos com telemetria válida.

## 1. Arquitetura e versão

| Fonte | Coleta/armazenamento | Versão declarada | Host local |
| --- | --- | --- | --- |
| FastAPI/Express/Host/cAdvisor | Prometheus | `v3.13.5` | `127.0.0.1:9090` |
| Eventos Docker `json-file` | Alloy → Loki | `v1.21.3` / `3.7.8` | Loki `127.0.0.1:3100` |
| MariaDB | Zabbix Agent 2/Server → PostgreSQL | `7.4.16`, PostgreSQL 16 | `127.0.0.1:8082` |
| Métricas/logs/Zabbix | Grafana | `13.2.4` | `127.0.0.1:3001` |
| Regras Prometheus | Alertmanager | `v0.34.1` | `127.0.0.1:9093` |
| Alertas opcionais | MITRE receiver | Python 3.12 / ATT&CK 19.2 | `127.0.0.1:8097` **se ativado** |

## 2. Conferir serviços

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || { echo "ERRO: configure infra/.env"; exit 1; }
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps prometheus alertmanager grafana loki alloy zabbix-db zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap
dc logs --tail=75 prometheus alertmanager grafana loki alloy
```

## 3. Prometheus: dados frescos

```bash
curl --noproxy '*' -fsS http://127.0.0.1:9090/-/ready
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/targets
curl --noproxy '*' -fsS http://127.0.0.1:9090/api/v1/rules
curl --noproxy '*' -fsSG --data-urlencode 'query=up' \
  http://127.0.0.1:9090/api/v1/query
```

A coleta é programada em 15s. Verificar `up` de `frontend`, `auth-service`, `accounts-api`, `payments-service`, `node-exporter`, `cadvisor` e `prometheus`. Targets por DNS de serviço **não provam scraping individual de cada réplica**.

## 4. Loki/Alloy: logs frescos

```bash
curl --noproxy '*' -fsS http://127.0.0.1:3100/ready
dc logs --tail=80 alloy loki
curl --noproxy '*' -fsSG \
  --data-urlencode 'query={compose_project=~".+"}' \
  --data-urlencode 'limit=20' \
  http://127.0.0.1:3100/loki/api/v1/query_range
```

Verificar labels `compose_project` e `container`, leitura dos arquivos Docker e política de retenção Loki `168h`. Sem logs recentes com label, checar pipeline em [Alloy](../../logging/alloy/README.md).

## 5. Grafana e Zabbix

```bash
curl --noproxy '*' -fsS http://127.0.0.1:3001/api/health
python3 scripts/validate-grafana-provisioning.py
dc logs --tail=80 zabbix-bootstrap zabbix-server zabbix-agent2
```

No Grafana conferir três datasources, importação dos três dashboards (**27 painéis declarados**) e queries executadas na janela. No Zabbix, conferir `bank-db-mariadb`, template MySQL Agent 2, Latest data e triggers. Um plugin saudável não prova item de banco monitorado.

## 6. Alertmanager/MITRE e resultado

Alertmanager `/api/v2/alerts` é somente sinal; `default-log` não dispara e-mail. O receiver MITRE **não integra a stack base** e depende de token/rede externa. Documente como `NÃO ATIVADO` se não houver overlay seguro. Finalizar com PASS/WARN/FAIL por cadeia: scrape → TSDB → datasource → painel; Docker logs → Alloy → Loki → Explore; Agent → Zabbix → Grafana; rule → Alertmanager.

Links: [Loki](../../logging/loki/README.md), [Grafana](../../monitoring/grafana/README.md), [Prometheus](../../monitoring/prometheus/README.md), [Zabbix](../../monitoring/zabbix/README.md), [playbooks](../playbooks/README.md).
