# Logging — guia do fluxo de logs no CJ-PROJECT

O pipeline declarado é **logs JSON Docker → Grafana Alloy → Grafana Loki → datasource Loki no Grafana**. O armazenamento de logs é independente das métricas Prometheus e do histórico MariaDB.

| Componente | Versão declarada | Configuração detalhada |
| --- | --- | --- |
| [Alloy](alloy/README.md) | `grafana/alloy:v1.21.3` | Tail de arquivos, parsing, labels e envio |
| [Loki](loki/README.md) | `grafana/loki:3.7.8` | TSDB filesystem, LogQL, retenção sete dias |
| [Grafana](../monitoring/grafana/README.md) | `grafana/grafana:13.2.4` | Explore e dashboards |

**Contratos importantes:** os containers precisam registrar logs via `json-file` e labels Compose, o path de logs do Docker no host precisa estar montado no Alloy e `compose_project` não pode estar vazio. O Loki usa `auth_enabled=false` em serviço ligado apenas a `127.0.0.1:3100`; não expor a rede externa.

Os volumes `loki_data` e `alloy_data` não devem ser removidos como forma de resolver falhas; preserve evidências e offsets. Consulte o [runbook de observabilidade](../docs/runbooks/OBSERVABILIDADE.md) e [playbook de logs ausentes](../docs/playbooks/LOGS_INDISPONIVEIS.md).
