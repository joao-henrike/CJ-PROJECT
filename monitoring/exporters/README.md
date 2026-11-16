# Exporters — métricas do host Linux e dos containers Docker

> **Escopo:** dois exporters declarados em [`infra/docker-compose.yml`](../../infra/docker-compose.yml) e coletados pelo [Prometheus](../prometheus/README.md). **Não são serviços de aplicação bancária**; fornecem métricas de infraestrutura. As versões são tags declaradas, não binários inspecionados em runtime.

## 1. Node Exporter

| Configuração | Valor na main | Significado |
| --- | --- | --- |
| Serviço | `node-exporter` | DNS Docker em `observability_net` |
| Imagem | `prom/node-exporter:v1.12.1` | Exporter Linux |
| Porta | `127.0.0.1:9100:9100` | Exposição local, não pública |
| Namespace | `pid: host` | Acesso aos PIDs do host (aumenta a visibilidade) |
| Montagens | `/proc:/host/proc:ro`, `/sys:/host/sys:ro`, `/:/rootfs:ro` | Visão do host com bind em leitura |
| Flags | `--path.procfs=/host/proc`, `--path.sysfs=/host/sys`, `--path.rootfs=/rootfs` | Ajustam raízes das métricas |
| Exclusão FS | `--collector.filesystem.mount-points-exclude=^/(sys\|proc\|dev\|host\|etc)($$\|/)` | Evita mounts especiais em métricas de espaço |
| Persistência | Nenhum volume próprio | Prometheus armazena séries |

Métricas usuais: `node_cpu_seconds_total`, `node_memory_MemAvailable_bytes`, `node_filesystem_avail_bytes`. A presença de um valor não confirma estado de APIs ou transações.

## 2. cAdvisor

| Configuração | Valor na main |
| --- | --- |
| Serviço | `cadvisor` |
| Imagem | `ghcr.io/google/cadvisor:v0.60.6` |
| Porta | `127.0.0.1:18080:8080` |
| Rede | `observability_net` |
| Montagens | `/:/rootfs:ro`, `/var/run:/var/run:ro`, `/sys:/sys:ro`, `/var/lib/docker/:/var/lib/docker:ro`, `/dev/disk/:/dev/disk:ro` |
| Uso | Métricas de CPU/memória por container, capacidade e identificação de workloads |
| Persistência | Sem volume próprio; Prometheus grava séries |

Métricas usuais: `container_cpu_usage_seconds_total`, `container_memory_working_set_bytes`. Nomes/labels dependem da configuração e versão efetiva. O acesso a mounts do host é sensível; não exponha a API do cAdvisor à rede pública.

## 3. Como são usados no projeto

Prometheus possui `scrape_configs` para `node-exporter:9100` e `cadvisor:8080` com intervalo global **15s**. Alertas como `ServidorIndisponivel` usam `up{job="node-exporter"}`; `ContainerAltoUsoCPU` usa séries do cAdvisor. Os dashboards `overview.json` e `disponibilidade-servicos.json` apresentam CPU e memória a partir dessa telemetria.

## 4. Testar realmente a coleta

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps node-exporter cadvisor prometheus
dc logs --tail=80 node-exporter cadvisor
curl --noproxy '*' -fsS http://127.0.0.1:9100/metrics -o /dev/null
curl --noproxy '*' -fsS http://127.0.0.1:18080/metrics -o /dev/null
curl --noproxy '*' -fsSG \
  --data-urlencode 'query=up{job=~"node-exporter|cadvisor"}' \
  http://127.0.0.1:9090/api/v1/query
```

Critério de aceite: exporters acessíveis, série Prometheus `up=1` para os dois jobs, timestamps de scrape recentes e painel Grafana com dados plausíveis. **Status `Running` sozinho não comprova scrape.** Se uma métrica faltar, consulte [runbook de observabilidade](../../docs/runbooks/OBSERVABILIDADE.md) e [playbook de alertas](../../docs/playbooks/ALERTA_PROMETHEUS.md).
