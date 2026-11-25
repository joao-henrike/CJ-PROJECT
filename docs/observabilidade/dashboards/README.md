# Catálogo de dashboards Grafana

[Observabilidade](../README.md)

| Dashboard | UID | Painéis |
| --- | --- | ---: |
| [Banco Aurora — Visao Geral (v0.1)](visao-geral.md) | banco-aurora-overview | 9 |
| [Banco Aurora — Disponibilidade dos Serviços](disponibilidade.md) | banco-aurora-disponibilidade | 10 |
| [Banco Aurora — Transações Bancárias](transacoes.md) | adrvtvk | 8 |
| [CJ BANK — Segurança Pós-Quântica](seguranca-pos-quantica.md) | cjbank-pqc-security | 24 |
| [Banco Aurora — Capacidade e Concorrência](capacidade.md) | cjbank-capacity | 10 |

| [CJ BANK — Saúde da Observabilidade](../../../monitoring/grafana/provisioning/dashboards/json/observability-health.json) | cjbank-observability-health | 24 |

| [CJ BANK — PostgreSQL do Zabbix](../../../monitoring/grafana/provisioning/dashboards/json/postgres-zabbix.json) | cjbank-postgres-zabbix | 7 |

Total: **7 dashboards, 92 painéis versionados**. Fonte: [provisionamento](../../../monitoring/grafana/provisioning/dashboards/dashboards.yml). O resultado de importação é distinto de evidência de métricas reais.

Os 79 painéis anteriores foram validados via API em 24/11/2026. Os seis novos painéis MITRE usam métricas coletadas e validadas na auditoria de 21:26 (-03:00), mas a importação e consultas do dashboard ampliado ainda requerem regressão. Lacunas não são substituídas por zeros.

Regressão 24/11/2026, 21:34 (-03:00): todos os 85 painéis importados e comparados com o Git, incluindo os 24 de Saúde da Observabilidade; consultas sem erros. A conferência visual segue pendente.

A expansão PostgreSQL utiliza famílias já coletadas; sete painéis novos aguardam validação via API e UI. Baseline anterior de 85 painéis permanece aprovado.

Regressão PostgreSQL dashboard 24/11/2026 21:44 (-03:00), commit 5fed7d6: 337 PASS, zero FAIL, 5 GAP; 7 dashboards, 92 painéis e 92 consultas por duas rotas; sete consultas PostgreSQL PASS em ambas, IDs e expressões importadas conferidos. Recarga Grafana PASS. Conferência visual e demais lacunas continuam pendentes.
