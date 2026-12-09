# Monitoramento — CJ Bank

Configuração versionada de métricas, alertas, dashboards, monitoramento do banco e enriquecimento de alertas. Logs ficam em [logging](../logging/README.md).

| Diretório | Responsabilidade |
| --- | --- |
| [prometheus](prometheus/README.md) | Métricas e regras |
| [grafana](grafana/README.md) | Datasources e dashboards |
| [zabbix](zabbix/README.md) | Monitoramento de MariaDB e templates |
| [alertmanager](alertmanager/README.md) | Agrupamento e roteamento de alertas |
| [exporters](exporters/README.md) | Host e containers |
| [mitre](mitre/README.md) | Enriquecimento ATT&CK integrado |

[Central de observabilidade](../docs/observabilidade/README.md) · [Manual completo](../docs/observabilidade/manual.md) · [Dashboards](../docs/observabilidade/dashboards/README.md) · [Runbook](../docs/runbooks/OBSERVABILIDADE.md)

[SIEM Wazuh](../docs/observabilidade/siem-wazuh.md) — correlação de eventos e alertas de segurança, integrado ao Loki/Grafana.
