# MITRE ATT&CK — enriquecimento opcional de alertas operacionais

> **Base local:** Enterprise ATT&CK `19.2` (STIX 2.1), declarada em [`data/version.txt`](data/version.txt). Versão do dataset **não** corresponde a versão de uma aplicação. Fonte: [`alert-technique-mapping.yml`](alert-technique-mapping.yml), [receptor](receiver/app.py), [Compose opcional](compose.mitre.yml), [inventário](inventory.yml).

## Papel, limites e arquitetura

Este módulo correlaciona nomes de alertas Prometheus/Alertmanager ou triggers Zabbix com **hipóteses MITRE ATT&CK**; não detecta malware, invasão ou ataque por si próprio. Mapeamentos  `MAP-001` a `MAP-010` são **provisórios**, inclusive os de disponibilidade e CPU que têm diversas causas benignas.

```text
Prometheus alert-rules -> Alertmanager
  -> webhook opcional /webhook/alertmanager (Bearer)
Zabbix webhook opcional -> /webhook/zabbix (Bearer)
  -> receptor FastAPI -> normalização + mapping YAML
  -> monitoring/mitre/output/events.jsonl
```

| Componente | Arquivo / valor | Aplicação |
| --- | --- | --- |
| Dataset ATT&CK | `data/enterprise-attack-19.2.json` | Catálogo STIX versionado, não API online |
| Versão | `data/version.txt` | 19.2 STIX 2.1 |
| Receptor | `receiver/app.py` | FastAPI Python 3.12 |
| Dependências Python | `receiver/requirements.txt` | `fastapi`, `uvicorn[standard]`, `PyYAML` **sem pins** |
| Endpoints | `GET /health`, `POST /webhook/alertmanager`, `POST /webhook/zabbix` | API interna |
| Autorização | `MITRE_WEBHOOK_TOKEN` Bearer | Token ausente → 503; inválido → 401 |
| Mapping | `alert-technique-mapping.yml` | Seleção por alertname/trigger e técnica |
| Persistência | `output/events.jsonl` | JSON Lines, contém dados operacionais |
| Bind host opcional | `127.0.0.1:8097:8000` | Somente se overlay incluído |
| Rede | `observability_net` externa com nome **fixo** no overlay | Requer conciliação com `COMPOSE_PROJECT_NAME` real |

## Como é aplicado — e o que NÃO está aplicado por padrão

`infra/docker-compose.yml` **não inclui** `mitre-receiver`. `monitoring/mitre/compose.mitre.yml` é separado e referencia `../monitoring/mitre/.env`, `secrets/alertmanager-token` e nome estático `cj-project-joaoh-local_observability_net`. Em instalações com outros nomes de projeto (como `cjbank-main-kali`), esse nome da rede **não coincide**, portanto **não é correto executá-lo cegamente**. O token referenciado pela configuração do Alertmanager base também precisa existir/montar; valide os arquivos e a política de rede antes de ativar o overlay.

**Não** invente tokens no documento, não copie valores do `infra/.env` e não exponha o webhook publicamente. Ativação requer revisão técnica específica do Compose e da rede do ambiente.

## Diagnóstico do modo opcional

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
# Conferir recursos versionados e hipótese do nome de rede
grep -nE 'observability_net|external:|name:|mitre-receiver|alertmanager-token' \
  monitoring/mitre/compose.mitre.yml
test -f monitoring/mitre/receiver/app.py
test -f monitoring/mitre/alert-technique-mapping.yml
# Só faz sentido quando receptor e rede opcional estiverem de fato implantados:
curl --noproxy '*' -fsS http://127.0.0.1:8097/health
```

A URL pode falhar legitimamente no modo base, pois MITRE é opcional. Depois de ativar com segurança: verificar auth 401 sem Bearer e aceite com Bearer *somente em laboratório*, correlacionar evento ao `output/events.jsonl` e validar classificação sem afirmar ataque.

## Critérios de aceite e evolução

- Receiver saudável + token obrigatório funcionando; rede e segredo controlados.
- Alertmanager entrega webhook no mesmo projeto; eventos normalizados preservam timestamp/asset/status.
- Mapping usa nomes efetivos da regra/trigger; quando não houver correspondência, a classificação deve permanecer vazia.
- Tratar `confidence` e `tactic` como **hipóteses** e registrar falsos positivos. Não há correlação temporal avançada implementada: o `MAP-010` explicitamente aponta isso.
- Logs, tokens e JSONL precisam de política de retenção e permissão antes de uso fora do laboratório.

Ver [playbook de alertas](../../docs/playbooks/ALERTA_PROMETHEUS.md), [runbook de observabilidade](../../docs/runbooks/OBSERVABILIDADE.md) e [visão geral MITRE](../README.md).
