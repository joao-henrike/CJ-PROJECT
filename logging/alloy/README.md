# Grafana Alloy — coletor de logs Docker

> **Versão declarada:** `grafana/alloy:v1.21.3`. Fontes: [Pipeline real](config.alloy), [Compose](../../infra/docker-compose.yml) e [configuração de Loki](../loki/loki-config.yml).

## Função

Alloy substitui a coleta anterior baseada em Promtail. Ele **lê arquivos locais do driver Docker `json-file`** e envia eventos para Loki. A declaração no código é **file-based**, não descoberta via API Docker. O pipeline é:

```text
loki.source.file "docker_files"
  -> loki.process "docker_json" (stage.json attrs, stage.docker,
     stage.json attrs: Compose project/service, stage.labels)
  -> loki.relabel "compose_only" (keep compose_project não vazio)
  -> loki.write "default" (http://loki:3100/loki/api/v1/push)
```

| Configuração | Valor | Consequência |
| --- | --- | --- |
| Imagem | `grafana/alloy:v1.21.3` | Pin por tag |
| Config | `logging/alloy/config.alloy`, bind read-only | Declarativo River |
| Pasta fonte | `/var/lib/docker/containers/*/*-json.log` | Apenas log driver `json-file` |
| Host bind | `DOCKER_CONTAINER_LOGS_DIR` ou `/var/lib/docker/containers` | Caminho real precisa existir |
| Persistência | `alloy_data:/var/lib/alloy/data` | Estado de tail/offset |
| Refresh de arquivos | `file_match.sync_period="5s"` | Detecta arquivos novos/rotacionados |
| Destino | `http://loki:3100/loki/api/v1/push` | DNS interno Docker |
| Labels | `compose_project`, `container` | Extraídos de `attrs`; confirmar no runtime |
| Filtro | `keep compose_project=.+` | Descarta workloads não Compose |
| Log Alloy | `info`, `logfmt` | Diagnóstico próprio |
| HTTP Alloy | `0.0.0.0:12345` **somente dentro do container** | Sem publicação no host |
| Permissões | `user: "0:473"`, read-only FS, `cap_drop ALL` | Acesso a arquivos Docker e estado do Alloy |
| Redes | `observability_net` | Loki e coleta |

## Comandos de operação no modo HTTPS

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps alloy loki
dc logs --tail=120 alloy
# Inspecionar apenas config e destino, sem exibir segredos
grep -E 'loki\.(source|process|relabel|write)|__path__|sync_period|url =|compose_project' logging/alloy/config.alloy
```

A validação ponta a ponta deve consultar Loki (ver [README Loki](../loki/README.md)). **Alloy Running ou ausência de erro no log não prova que os eventos chegaram.**

## Diagnóstico

- Sem novos logs: confira se o host usa driver `json-file`, se `DOCKER_CONTAINER_LOGS_DIR` corresponde à pasta real e se o container tem permissão de leitura.
- Eventos descartados: verifique atributos/labels escritos pelo driver; a regra `compose_only` elimina entradas sem `compose_project`.
- Atraso na ingestão: verifique `file_match`, `loki.write`, disponibilidade de `loki:3100` e retenção do Loki.
- Volume de logs elevado: rotação Docker é `max-size: 10m`, `max-file: 3`, `compress: true` nos serviços com overlay; o armazenamento Loki possui retenção própria de sete dias.
- Alteração de `config.alloy`: valide em laboratório e reinicie somente o serviço com o **mesmo** conjunto de overlays; preserve offsets e `alloy_data`.

**Segurança:** o mount de logs Docker pode expor eventos de múltiplos serviços; não divulgue linhas com sessões, tokens ou dados pessoais. Ver [runbook](../../docs/runbooks/OBSERVABILIDADE.md) e [playbook de falha de logs](../../docs/playbooks/LOGS_INDISPONIVEIS.md).
