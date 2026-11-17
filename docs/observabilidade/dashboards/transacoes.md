# Banco Aurora — Transações Bancárias

[Catálogo](README.md) · [JSON provisionado](../../../monitoring/grafana/provisioning/dashboards/json/transacoes-bancarias.json)

UID: `adrvtvk`. Painéis versionados: **8**. As expressões abaixo são declaradas no JSON; dados ausentes não significam zero e configuração não comprova coleta operacional. Contadores reiniciam com processos e não substituem a contabilidade SQL.

## 1. Total de transferências

```text
sum(bank_transfers_total)
```

## 2. Transferências aprovadas

```text
sum(bank_transfers_total{status="success"})
```

## 3. Transferências rejeitadas

```text
sum(bank_transfers_total{status="failed"})
```

## 4. Total de pagamentos

```text
sum(bank_payments_total)
```

## 5. Pagamentos rejeitados

```text
sum(bank_payments_total{status="failed"})
```

## 6. Evolução das transferências

```text
sum(increase(bank_transfers_total{status="success"}[5m]))
```

```text
sum(increase(bank_transfers_total{status="failed"}[5m]))
```

## 7. Evolução dos pagamentos

```text
sum(increase(bank_payments_total{status="failed"}[5m]))
```

## 8. Taxa de sucesso das transferências (%)

```text
100 *
sum(rate(bank_transfers_total{status="success"}[5m]))
/
sum(rate(bank_transfers_total[5m]))
```
