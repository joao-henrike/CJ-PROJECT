# Banco Aurora — Segurança Pós-Quântica

[Catálogo](README.md) · [JSON provisionado](../../../monitoring/grafana/provisioning/dashboards/json/pqc-security.json)

UID: `cjbank-pqc-security`. Painéis versionados: **5**. As expressões abaixo são declaradas no JSON; dados ausentes não significam zero e configuração não comprova coleta operacional. Contadores reiniciam com processos e não substituem a contabilidade SQL.

## 1. Assinatura habilitada (alvos coletados)

```text
min(cjbank_pqc_receipt_enabled{job="accounts-api"})
```

## 2. Comprovantes assinados (1 h)

```text
sum(increase(cjbank_pqc_receipts_total{result="signed"}[1h]))
```

## 3. Falhas de assinatura (1 h)

```text
sum(increase(cjbank_pqc_receipts_total{result="error"}[1h]))
```

## 4. Requisições PQC por resultado (5 min)

```text
sum by (result) (rate(cjbank_pqc_receipts_total[5m]))
```

## 5. Disponibilidade do Accounts API

```text
up{job="accounts-api"}
```
