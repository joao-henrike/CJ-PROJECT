# Prometheus

[Observabilidade](README.md) · [Componente](../../monitoring/prometheus/README.md)

Sete scrape jobs declarados, quatro com DNS service discovery por réplica. O arquivo alert-rules.yml contém dez regras. A coleta por IP não prova readiness e as identidades mudam em recriações. [Configuração](../../monitoring/prometheus/prometheus.yml).

Os YAML de configuração e regras são incorporados à imagem pelo [Dockerfile](../../monitoring/prometheus/Dockerfile), com leitura permitida ao usuário não privilegiado independentemente do umask do checkout. Alterações exigem rebuild e recriação do serviço, preservando o volume TSDB.
