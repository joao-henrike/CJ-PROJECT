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

| [CJ BANK — Nginx e Borda HTTP](../../../monitoring/grafana/provisioning/dashboards/json/nginx-edge.json) | cjbank-nginx-edge | 10 |

Total: **8 dashboards, 102 painéis versionados**. Fonte: [provisionamento](../../../monitoring/grafana/provisioning/dashboards/dashboards.yml). O resultado de importação é distinto de evidência de métricas reais.

Os 79 painéis anteriores foram validados via API em 24/11/2026. Os seis novos painéis MITRE usam métricas coletadas e validadas na auditoria de 21:26 (-03:00), mas a importação e consultas do dashboard ampliado ainda requerem regressão. Lacunas não são substituídas por zeros.

Regressão 24/11/2026, 21:34 (-03:00): todos os 85 painéis importados e comparados com o Git, incluindo os 24 de Saúde da Observabilidade; consultas sem erros. A conferência visual segue pendente.

A expansão PostgreSQL utiliza famílias já coletadas; sete painéis novos aguardam validação via API e UI. Baseline anterior de 85 painéis permanece aprovado.

Regressão PostgreSQL dashboard 24/11/2026 21:44 (-03:00), commit 5fed7d6: 337 PASS, zero FAIL, 5 GAP; 7 dashboards, 92 painéis e 92 consultas por duas rotas; sete consultas PostgreSQL PASS em ambas, IDs e expressões importadas conferidos. Recarga Grafana PASS. Conferência visual e demais lacunas continuam pendentes.

Regressão 24/11/2026 21:50 (-03:00), commit a898688: 374 PASS, zero FAIL, 4 GAP; 14 jobs, 21 targets UP e 14 regras saudáveis/inativas; 8 famílias Nginx, cada uma com quatro séries e componentes identificados; 248 séries no job, quatro exporters sem portas publicadas, HTTPS tls-health OK e /stub_status HTTP 404 no listener HTTPS. Loki registrou quatro linhas por exporter. Os 92 painéis anteriores permaneceram importados e as 92 consultas sem erros de execução (20 resultados NO_DATA em duas rotas). O teste não comprova isolamento de todas as origens nem disparo efetivo da nova regra.

Novo dashboard Nginx: dez painéis aguardam regressão via API e UI. A coleta das famílias subjacentes está comprovada.

Regressão 24/11/2026 21:53 (-03:00), commit fb3ecec: 395 PASS, zero FAIL, 4 GAP, 8 dashboards e 102 painéis sincronizados, 102 consultas por duas rotas. Nginx: 8 consultas PASS e 2 ZERO com amostras nas duas rotas; importação e expressões confirmadas. Inspeção visual pendente.
