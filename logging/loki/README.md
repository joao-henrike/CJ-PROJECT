# Loki — armazenamento e consulta de logs do CJ-PROJECT

> **Fonte na `main`:** [configuração efetiva](loki-config.yml), [serviço Compose](../../infra/docker-compose.yml), [overlay de segurança](../../infra/docker-compose.security.yml), [datasource Grafana](../../monitoring/grafana/provisioning/datasources/datasources.yml). **Versão de imagem declarada:** `grafana/loki:3.7.8` (tag; digest e binário executado precisam ser verificados no host).

## 1. Para que serve e como é aplicado

Loki armazena os **logs emitidos pelos containers Docker** e os expõe para pesquisa LogQL e dashboards Grafana. Fluxo: containers → driver Docker `json-file` → Alloy → endpoint HTTP `http://loki:3100/loki/api/v1/push` → dados no volume `loki_data` → datasource `Loki` no Grafana. Loki **não** faz scraping direto dos arquivos Docker; esse é o papel do [Alloy](../alloy/README.md).

| Parâmetro | Valor declarado | Origem / significado |
| --- | --- | --- |
| Imagem | `grafana/loki:3.7.8` | Compose base |
| Serviço | `loki` | Nome DNS interno Docker |
| HTTP no host | `127.0.0.1:3100:3100` | Somente loopback |
| Rede | `observability_net` | Alcança Alloy/Grafana |
| Config montada | `../logging/loki/loki-config.yml:/etc/loki/loki-config.yml:ro` | YAML de inicialização |
| Comando | `-config.file=/etc/loki/loki-config.yml` | Usa arquivo do repositório |
| Volume | `loki_data:/loki` | Dados persistentes de índices/chunks/compactor |
| `auth_enabled` | `false` | Não expor à rede externa |
| `http_listen_port` | `3100` | API Loki |
| `replication_factor` | `1` | Instância única, **sem HA** |
| KV ring | `inmemory` | Sem serviço de coordenação externo |
| Esquema | `tsdb`, `schema: v13`, filesystem | Declarado desde 2024-01-01 |
| Index | prefixo `index_`, período `24h` | Partições de índice |
| Retenção | `168h` (7 dias) | Depende do compactor |
| Idade máxima de amostras antigas | `168h` | Rejeita amostras anteriores |
| Compactor | intervalo `10m`, atraso de exclusão `2h`, `10` workers | Aplica retenção; exclusão não é instantânea |
| Config de segurança | `read_only: true`, tmpfs `/tmp`, `cap_drop: ALL` | Overlay, com volume gravável `/loki` |

## 2. Subir, inspecionar e validar

Os comandos devem ser executados **na raiz do clone Git** com o mesmo projeto Compose já inicializado; não imprimem `infra/.env`.

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps loki alloy grafana
dc logs --tail=100 loki
curl --noproxy '*' -fsS http://127.0.0.1:3100/ready
```

Consultar logs recentes (resultado depende da ingestão efetiva do Alloy):

```bash
curl --noproxy '*' -fsSG \
  --data-urlencode 'query={compose_project=~".+"}' \
  --data-urlencode 'limit=20' \
  http://127.0.0.1:3100/loki/api/v1/query_range
```

No Grafana, abra **Explore → Loki** (`http://127.0.0.1:3001`). Comece com a expressão LogQL `{compose_project=~".+"}` e refine por `container="frontend"` quando essa label estiver presente. O hostname/port do **datasource interno** é `http://loki:3100`, não localhost visto de dentro do Grafana.

## 3. Troubleshooting e limitações

| Sintoma | Diagnóstico seguro | Possível motivo |
| --- | --- | --- |
| `/ready` falha | `dc ps loki`; `dc logs --tail=100 loki` | Configuração, permissão do volume, inicialização |
| Grafana mostra `No data` | Conferir fonte Loki, logs Alloy e JSON do Docker | Alloy sem acesso aos logs ou labels `compose_project` ausentes |
| Logs apenas de alguns serviços | Conferir `logging.labels` e `DOCKER_CONTAINER_LOGS_DIR` | Filtro do Alloy mantém somente logs com label Compose |
| Disco cresce | Auditar armazenamento `loki_data` e compactor | Retenção depende de execução e espaço disponível |
| Consulta lenta | Reduzir janela LogQL, verificar logs do Loki | Single-node/filesystem, seleção ampla de streams |
| Exposição indevida | Conferir `dc ps` e bind `127.0.0.1` | `auth_enabled: false`; evitar publicação |

**Não remova `loki_data` para corrigir falhas.** Preservar evidências de incidentes é prioridade antes de qualquer retenção/limpeza. Os logs podem conter informações operacionais; não publicar dumps integrais ou tokens.

## 4. Critério de aceite

Loki responde `/ready`; Alloy tem logs sem erros persistentes; pelo menos uma consulta LogQL retorna entradas recentes com `compose_project`; datasource Grafana consulta o mesmo intervalo. Ver [runbook de observabilidade](../../docs/runbooks/OBSERVABILIDADE.md) e [playbook de perda de logs](../../docs/playbooks/LOGS_INDISPONIVEIS.md). **Container Running não garante ingestão.**
