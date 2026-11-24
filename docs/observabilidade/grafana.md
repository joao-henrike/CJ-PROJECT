# Grafana

[Observabilidade](README.md) · [Componente](../../monitoring/grafana/README.md)

Cinco dashboards e 61 painéis versionados; datasources Prometheus, Loki e Zabbix conforme provisionamento. [Catálogo atualizado](dashboards/README.md).

## Incidente de plugins — 24/11/2026

Grafana 13.2.4 com root filesystem somente leitura: o instalador tentou atualizar os plugins distribuídos na imagem (Prometheus e Loki), falhou com `read-only file system` e deixou ambos desregistrados (`plugin.notRegistered`, HTTP 404 em health e query). Os datasources provisionados permaneciam cadastrados e os serviços de origem respondiam diretamente.

Correção em `infra/docker-compose.yml`: `GF_PLUGINS_PREINSTALL_AUTO_UPDATE: "false"`. Preservar `read_only: true` no overlay security, o volume grafana_data e o plugin Zabbix fixado. Atualizar a imagem e plugins por revisão e testes explícitos, não por atualização automática na inicialização.

Evidência manual após recriar apenas Grafana: `POST /api/ds/query` retornou 11 frames/11 linhas para `up`, 4 frames/244 linhas para RPS por job, 2 frames/2 linhas para estado PQC e 100 linhas de logs do projeto via Loki. O Zabbix havia passado no health antes da recriação e deve ser revalidado. Estes resultados não homologam todos os painéis nem sua renderização.

No mesmo ciclo, a reinicialização do host revelou que os backends usavam efetivamente `on-failure` e não retornavam após saída limpa. As seis réplicas foram recuperadas e atualizadas localmente para `unless-stopped`; a declaração redundante de `deploy.restart_policy` foi removida dos quatro serviços de aplicação (incluindo frontend preventivamente), mantendo réplicas e `restart: unless-stopped`. A recuperação após nova inicialização do host permanece a comprovar. Não reiniciar o host apenas para preencher um dashboard.

Auditoria em andamento: 61 consultas executadas diretamente nas origens (38 valores não zero finitos, 13 zero, 8 sem dados, 1 NaN/Inf, 1 parcialmente não finita). Os zeros e ausência de alertas/eventos não são automaticamente defeitos. Falta executar todas as consultas via Grafana, revisar labels, filtros e semântica, verificar os painéis renderizados e os eventos reais de laboratório; não usar mocks nem zeros artificiais para ocultar falhas.
