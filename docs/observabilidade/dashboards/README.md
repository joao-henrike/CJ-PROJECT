# Catálogo de dashboards Grafana

[Observabilidade](../README.md)

| Dashboard | UID | Painéis |
| --- | --- | ---: |
| [Banco Aurora — Visao Geral (v0.1)](visao-geral.md) | banco-aurora-overview | 9 |
| [Banco Aurora — Disponibilidade dos Serviços](disponibilidade.md) | banco-aurora-disponibilidade | 10 |
| [Banco Aurora — Transações Bancárias](transacoes.md) | adrvtvk | 8 |
| [CJ BANK — Segurança Pós-Quântica](seguranca-pos-quantica.md) | cjbank-pqc-security | 24 |
| [Banco Aurora — Capacidade e Concorrência](capacidade.md) | cjbank-capacity | 10 |

| [CJ BANK — Saúde da Observabilidade](../../../monitoring/grafana/provisioning/dashboards/json/observability-health.json) | cjbank-observability-health | 18 |

Total: **6 dashboards, 79 painéis versionados**. Fonte: [provisionamento](../../../monitoring/grafana/provisioning/dashboards/dashboards.yml). O resultado de importação é distinto de evidência de métricas reais.

O novo painel usa métricas nativas verificadas nos endpoints em 24/11/2026; coleta e consultas em execução ainda requerem validação. Lacunas não são substituídas por zeros.
