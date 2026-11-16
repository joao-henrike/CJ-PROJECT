# Alertmanager — agrupamento e encaminhamento de alertas

> **Versão Compose:** `prom/alertmanager:v0.34.1`. Fonte: [alertmanager.yml](alertmanager.yml), [serviço Compose](../../infra/docker-compose.yml) e [overlay MITRE](../mitre/compose.mitre.yml).

## Arquitetura e valores

Prometheus avalia [regras](../prometheus/alert-rules.yml) e envia alertas a `http://alertmanager:9093`. Alertmanager não cria métricas nem detecta incidentes por conta própria; ele **deduplica/agrupa/roteia** os alertas recebidos.

| Parâmetro | Valor |
| --- | --- |
| Imagem | `prom/alertmanager:v0.34.1` |
| URL host | `http://127.0.0.1:9093` (loopback) |
| Rede | `observability_net` |
| Config | `../monitoring/alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro` |
| `group_by` | `alertname`, `severity` |
| `group_wait` | `10s` |
| `group_interval` | `30s` |
| `repeat_interval` | `1h` |
| Receiver default | `default-log` **sem notificação externa** |
| Rota adicional | `mitre-correlator`, qualquer `alertname`, `continue: true` |
| Webhook MITRE | `http://mitre-receiver:8000/webhook/alertmanager` |
| Credencial webhook | `/etc/alertmanager/secrets/mitre-token` |

**Lacuna relevante:** no Compose base a pasta do token e o serviço `mitre-receiver` não são montados/instanciados; o [overlay MITRE](../mitre/compose.mitre.yml) é opcional, usa rede externa nomeada explicitamente e precisa de secrets locais. Por isso, a prontidão e a entrega do receiver devem ser **verificadas**, não assumidas. A presença de `default-log` não configura e-mail, Discord ou PagerDuty.

## Diagnóstico não destrutivo

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps alertmanager prometheus
dc logs --tail=120 alertmanager
curl --noproxy '*' -fsS http://127.0.0.1:9093/-/ready
curl --noproxy '*' -fsS http://127.0.0.1:9093/api/v2/alerts
```

Compare alertas em `/api/v1/alerts` do Prometheus e `/api/v2/alerts` do Alertmanager. Se o status HTTP for 200 sem alertas, não implica que todas as regras produziram séries. Para falha de inicialização, comece pelos logs de arquivo de token inacessível, formato YAML e porta.

## Segurança, operação e aceite

- A configuração é file-based; alterações pedem validação da sintaxe e recarga/reinício controlado, observando logs.
- Regras de inibição configuram `critical` inibindo `warning` para o **mesmo alertname**; não significam supressão geral de alertas.
- Não envie tokens para chat/CI e não substitua a implementação local por um webhook público inseguro.
- Aceite: endpoint `/-/ready`, regras no Prometheus, rota válida, receiver existente/saudável e teste de entrega no ambiente de laboratório; registrar resultado por commit.

Veja [runbook de observabilidade](../../docs/runbooks/OBSERVABILIDADE.md), [playbook de alerta](../../docs/playbooks/ALERTA_PROMETHEUS.md) e [componente MITRE](../mitre/README.md).
