# Banco Aurora — Capacidade e Concorrência

[Catálogo](README.md) · [JSON provisionado](../../../monitoring/grafana/provisioning/dashboards/json/capacity.json)

UID: `cjbank-capacity`. Painéis versionados: **10**. As expressões abaixo são declaradas no JSON; dados ausentes não significam zero e configuração não comprova coleta operacional. Contadores reiniciam com processos e não substituem a contabilidade SQL.

## 1. RPS por serviço

```text
sum by (job) (rate(bank_http_requests_total[5m]))
```

## 2. Latência P95

```text
histogram_quantile(0.95, sum by (le, job) (rate(bank_http_request_duration_seconds_bucket[5m])))
```

## 3. Ocupação HTTP por réplica

```text
100 * bank_http_inflight_requests / bank_http_inflight_capacity
```

## 4. Rejeições por sobrecarga

```text
sum by (job) (rate(bank_http_overload_rejections_total[5m]))
```

## 5. Ocupação pool MariaDB

```text
100 * bank_db_pool_in_use / bank_db_pool_capacity
```

## 6. Espera P95 do pool

```text
histogram_quantile(0.95, sum by (le, job) (rate(bank_db_pool_wait_seconds_bucket[5m])))
```

## 7. Timeouts do pool

```text
sum by (job) (increase(bank_db_pool_timeouts_total[5m]))
```

## 8. Réplicas coletadas

```text
sum by (job) (up{job=~"frontend|auth-service|accounts-api|payments-service"})
```

## 9. Tarefas agendadas finalizadas

```text
sum(rate(bank_scheduled_jobs_processed_total[5m]))
```

## 10. Erros do worker

```text
sum(increase(bank_scheduled_worker_errors_total[5m]))
```
