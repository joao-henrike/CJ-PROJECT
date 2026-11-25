# Prometheus

[Observabilidade](README.md) · [Componente](../../monitoring/prometheus/README.md)

Quatorze scrape jobs declarados, quatro com DNS service discovery por réplica e seis endpoints de observabilidade (Alertmanager, Grafana, Loki, Alloy, MITRE e PostgreSQL exporter). O arquivo alert-rules.yml contém quatorze regras. A ausência total de targets de um job da aplicação é monitorada; perda parcial ainda exige baseline independente. Os quatro endpoints foram verificados em 24/11/2026; a expansão anterior foi homologada (15 targets UP); a nova coleta MITRE requer regressão. A coleta por IP não prova readiness e as identidades mudam em recriações. [Configuração](../../monitoring/prometheus/prometheus.yml).

Os YAML de configuração e regras são incorporados à imagem pelo [Dockerfile](../../monitoring/prometheus/Dockerfile), com leitura permitida ao usuário não privilegiado independentemente do umask do checkout. Alterações exigem rebuild e recriação do serviço, preservando o volume TSDB.

O job postgres-exporter usa pg_monitor no PostgreSQL do Zabbix; validação local pendente. O alerta ZabbixPostgresUnavailable verifica a existência e o estado de pg_up.

O job nginx-exporter tem três alvos estáticos e um TLS edge opcional descoberto por DNS; esperado 21 targets no perfil HTTPS. Ver [detalhes](../../monitoring/prometheus/README.md). Implantação pendente de regressão. PostgreSQL já foi homologado na auditoria de 24/11/2026.
