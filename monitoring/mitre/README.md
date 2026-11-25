# MITRE ATT&CK — enriquecimento de alertas operacionais

> **Base local:** Enterprise ATT&CK 19.2 (STIX 2.1), declarada em [data/version.txt](data/version.txt). O catálogo não é uma versão de aplicação. Fontes: [mapping](alert-technique-mapping.yml), [receptor](receiver/app.py), [Compose base](../../infra/docker-compose.yml).

## Papel e limites

Correlaciona alertas Prometheus/Alertmanager e triggers Zabbix com hipóteses ATT&CK. Mapeamentos MAP-001 a MAP-010 são provisórios; não constituem prova de ataque. A entrega Zabbix ainda exige configuração e teste próprios.

Prometheus → Alertmanager → webhook autenticado → MITRE Receiver → volume JSONL.

## Provisionamento integrado

O Compose base inclui mitre-secret-init (one-shot, sem rede), mitre-receiver e Alertmanager. O init gera um token criptograficamente aleatório somente se não existir, no volume mitre_webhook_secret. O arquivo é 0440, diretório 0750, grupo 65534; ambos os consumidores montam o volume somente leitura. Não exibir o conteúdo. Reutilizar o volume preserva a credencial. Não executar o antigo overlay de auditoria local: o [overlay legado](compose.mitre.yml) tornou-se compatibilidade sem alterações.

O receiver usa DNS do projeto na observability_net, sem porta publicada. O volume mitre_audit_events mantém o JSONL em /app/output/events.jsonl (mesmo nome usado no teste anterior). Não remover volumes para atualizar. Nenhum evento operacional novo precisa ser gravado em arquivos rastreados pelo Git; os arquivos históricos versionados não foram alterados. A política de retenção, deduplicação e migração de registros históricos ainda precisa ser definida. Dependências Python ainda requerem pinagem/revisão.

```bash
cd "$(git rev-parse --show-toplevel)"
sudo docker compose --env-file infra/.env --profile https \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml -f infra/docker-compose.pqc.yml \
  up -d --build mitre-secret-init mitre-receiver alertmanager
```

## Evidência de 24/11/2026

Antes da correção: 31 tentativas webhook, 31 falhas; receiver inexistente, token não montado. Em configuração local de auditoria, autenticação, leitura do token, rejeição HTTP 401, armazenamento gravável e ciclo completo foram comprovados. Regra temporária ObservabilityAudit_1795560877 observou a saúde do Prometheus principal; Alertmanager entregou e receiver persistiu firing e resolved. Nenhum serviço bancário foi interrompido. Eventos de diagnóstico não são incidentes de segurança. A configuração integrada versionada é uma evolução dessa configuração local e deve passar pela regressão após atualização.

## Critérios de aceite

- Init concluído; receiver saudável, interno e autenticado.
- Entrega real de firing e resolved com identificador de teste.
- Eventos persistidos e classificação vazia quando não existe mapping.
- Sem credenciais versionadas, sem exposição pública, sem alegação de ataque baseada apenas na associação ATT&CK.

Ver [playbook de alertas](../../docs/playbooks/ALERTA_PROMETHEUS.md) e [runbook de observabilidade](../../docs/runbooks/OBSERVABILIDADE.md).

## Métricas próprias

O endpoint interno /metrics expõe eventos gravados por origem, estado e finalidade (diagnostic/operational), falhas de escrita e disponibilidade baseada em permissões do armazenamento. Contadores iniciam em zero em cada processo; não representam o histórico JSONL nem incidentes únicos. O healthcheck verifica token, arquivo de mapeamento legível e permissões de escrita. O scraper mitre-receiver usa a rede interna e não publica portas. A auditoria ativa valida a finalidade diagnóstica e a coleta dos contadores após firing/resolved. A retenção, deduplicação, durabilidade diante de perda de energia e entrega Zabbix continuam pendentes. A configuração anterior permanente já foi homologada (dois ciclos diagnósticos, quatro registros íntegros); a instrumentação nova foi homologada em 24/11/2026: 12 séries de eventos, uma de falhas, uma de armazenamento; teste ObservabilityAudit_1795566461102464433 persistiu e contabilizou firing/resolved com finalidade diagnóstica.

O dashboard [Saúde da Observabilidade](../grafana/provisioning/dashboards/json/observability-health.json) inclui seis novos painéis MITRE, aguardando regressão da importação e das consultas Grafana.
