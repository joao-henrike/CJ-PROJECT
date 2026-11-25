# Prometheus

[Observabilidade](README.md) · [Componente](../../monitoring/prometheus/README.md)

Doze scrape jobs declarados, quatro com DNS service discovery por réplica e cinco endpoints de observabilidade (Alertmanager, Grafana, Loki, Alloy e MITRE). O arquivo alert-rules.yml contém doze regras. A ausência total de targets de um job da aplicação é monitorada; perda parcial ainda exige baseline independente. Os quatro endpoints foram verificados em 24/11/2026; a expansão anterior foi homologada (15 targets UP); a nova coleta MITRE requer regressão. A coleta por IP não prova readiness e as identidades mudam em recriações. [Configuração](../../monitoring/prometheus/prometheus.yml).

Os YAML de configuração e regras são incorporados à imagem pelo [Dockerfile](../../monitoring/prometheus/Dockerfile), com leitura permitida ao usuário não privilegiado independentemente do umask do checkout. Alterações exigem rebuild e recriação do serviço, preservando o volume TSDB.
