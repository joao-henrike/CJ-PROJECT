# Banco Aurora — Disponibilidade dos Serviços

[Catálogo](README.md) · [JSON provisionado](../../../monitoring/grafana/provisioning/dashboards/json/disponibilidade-servicos.json)

UID: `banco-aurora-disponibilidade`. Painéis versionados: **10**. As expressões abaixo são declaradas no JSON; dados ausentes não significam zero e configuração não comprova coleta operacional. Contadores reiniciam com processos e não substituem a contabilidade SQL.

## 1. Disponibilidade dos canais digitais

```text
avg(up{job=~"frontend|auth-service|accounts-api|payments-service"}) * 100
```

## 2. Erros HTTP por Serviço (4xx/5xx)

```text
sum by (job, status) (
  rate(bank_http_request_duration_seconds_count{
    job=~"auth-service|accounts-api|payments-service|frontend",
    status=~"[45].."
  }[5m])
)
```

## 3. Servicos no ar (up=1)

```text
sum(up{job=~"frontend|auth-service|accounts-api|payments-service"})
```

## 4. % de transferências com sucesso (15m)

```text
100 * (sum(rate(bank_transfers_total{status="success"}[15m])) or vector(0)) / sum(rate(bank_transfers_total[15m]))
```

## 5. Taxa de logins malsucedidos (eventos/s, janela de 5 min)

```text
sum(rate(bank_login_attempts_total{result="failure"}[5m]))
```

## 6. Taxa de requisicoes por servico

```text
sum by (servico) (rate(bank_http_requests_total[1m]))
```

## 7. Tempo medio de resposta da API (accounts-api)

```text
sum(rate(bank_http_request_duration_seconds_sum{servico="accounts-api"}[5m])) / sum(rate(bank_http_request_duration_seconds_count{servico="accounts-api"}[5m]))
```

## 8. CPU por contêiner (% de um núcleo)

```text
100 * sum by (name) (rate(container_cpu_usage_seconds_total{name=~".*-(firewall|gateway|gateway-standby|frontend|auth-service|accounts-api|payments-service|load-generator|db|zabbix-db|zabbix-server|zabbix-web|zabbix-agent2|zabbix-bootstrap|zabbix-db-monitor-setup|prometheus|alertmanager|node-exporter|cadvisor|grafana|loki|alloy|autoscaler)-[0-9]+"}[5m]))
```

## 9. Memoria por conteiner

```text
container_memory_usage_bytes{name=~".*-(firewall|gateway|gateway-standby|frontend|auth-service|accounts-api|payments-service|load-generator|db|zabbix-db|zabbix-server|zabbix-web|zabbix-agent2|zabbix-bootstrap|zabbix-db-monitor-setup|prometheus|alertmanager|node-exporter|cadvisor|grafana|loki|alloy|autoscaler)-[0-9]+"}
```

## 10. Logs recentes (containers descobertos pelo Alloy)

```text
{job="containers"}
```
