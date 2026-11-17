# Banco Aurora — Visao Geral (v0.1)

[Catálogo](README.md) · [JSON provisionado](../../../monitoring/grafana/provisioning/dashboards/json/overview.json)

UID: `banco-aurora-overview`. Painéis versionados: **9**. As expressões abaixo são declaradas no JSON; dados ausentes não significam zero e configuração não comprova coleta operacional. Contadores reiniciam com processos e não substituem a contabilidade SQL.

## 1. Disponibilidade dos canais digitais

```text
avg(up{job=~"frontend|auth-service|accounts-api|payments-service"}) * 100
```

## 2. Servicos no ar (up=1)

```text
sum(up{job=~"frontend|auth-service|accounts-api|payments-service"})
```

## 3. % de transferencias com sucesso (5m)

```text
100 * sum(rate(bank_transfers_total{status="success"}[5m])) / sum(rate(bank_transfers_total[5m]))
```

## 4. Taxa de logins malsucedidos (eventos/s, janela de 5 min)

```text
sum(rate(bank_login_attempts_total{result="failure"}[5m]))
```

## 5. Taxa de requisicoes por servico

```text
sum by (servico) (rate(bank_http_requests_total[1m]))
```

## 6. Tempo medio de resposta da API (accounts-api)

```text
rate(bank_http_request_duration_seconds_sum{servico="accounts-api"}[5m]) / rate(bank_http_request_duration_seconds_count{servico="accounts-api"}[5m])
```

## 7. CPU por conteiner

```text
sum by (name) (rate(container_cpu_usage_seconds_total{name=~".*-(firewall|gateway|gateway-standby|frontend|auth-service|accounts-api|payments-service|load-generator|db|zabbix-db|zabbix-server|zabbix-web|zabbix-agent2|zabbix-bootstrap|zabbix-db-monitor-setup|prometheus|alertmanager|node-exporter|cadvisor|grafana|loki|alloy|autoscaler)-[0-9]+"}[1m]))
```

## 8. Memoria por conteiner

```text
container_memory_usage_bytes{name=~".*-(firewall|gateway|gateway-standby|frontend|auth-service|accounts-api|payments-service|load-generator|db|zabbix-db|zabbix-server|zabbix-web|zabbix-agent2|zabbix-bootstrap|zabbix-db-monitor-setup|prometheus|alertmanager|node-exporter|cadvisor|grafana|loki|alloy|autoscaler)-[0-9]+"}
```

## 9. Logs recentes (containers descobertos pelo Alloy)

```text
{job="containers"}
```
