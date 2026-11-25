# Prometheus

[Observabilidade](README.md) · [Componente](../../monitoring/prometheus/README.md)

Quatorze scrape jobs declarados, quatro com DNS service discovery por réplica e seis endpoints de observabilidade (Alertmanager, Grafana, Loki, Alloy, MITRE e PostgreSQL exporter). O arquivo alert-rules.yml contém quatorze regras. A ausência total de targets de um job da aplicação é monitorada; perda parcial ainda exige baseline independente. Os quatro endpoints foram verificados em 24/11/2026; a expansão anterior foi homologada (15 targets UP); a nova coleta MITRE requer regressão. A coleta por IP não prova readiness e as identidades mudam em recriações. [Configuração](../../monitoring/prometheus/prometheus.yml).

Os YAML de configuração e regras são incorporados à imagem pelo [Dockerfile](../../monitoring/prometheus/Dockerfile), com leitura permitida ao usuário não privilegiado independentemente do umask do checkout. Alterações exigem rebuild e recriação do serviço, preservando o volume TSDB.

O job postgres-exporter usa pg_monitor no PostgreSQL do Zabbix; validação local pendente. O alerta ZabbixPostgresUnavailable verifica a existência e o estado de pg_up.

O job nginx-exporter tem três alvos estáticos e um TLS edge opcional descoberto por DNS; esperado 21 targets no perfil HTTPS. Ver [detalhes](../../monitoring/prometheus/README.md). Implantação pendente de regressão. PostgreSQL já foi homologado na auditoria de 24/11/2026.

Regressão 24/11/2026 21:50 (-03:00), commit a898688: 374 PASS, zero FAIL, 4 GAP; 14 jobs, 21 targets UP e 14 regras saudáveis/inativas; 8 famílias Nginx, cada uma com quatro séries e componentes identificados; 248 séries no job, quatro exporters sem portas publicadas, HTTPS tls-health OK e /stub_status HTTP 404 no listener HTTPS. Loki registrou quatro linhas por exporter. Os 92 painéis anteriores permaneceram importados e as 92 consultas sem erros de execução (20 resultados NO_DATA em duas rotas). O teste não comprova isolamento de todas as origens nem disparo efetivo da nova regra.

Regressão 24/11/2026 21:53 (-03:00), commit fb3ecec: 395 PASS, zero FAIL, 4 GAP, 8 dashboards e 102 painéis sincronizados, 102 consultas por duas rotas. Nginx: 8 consultas PASS e 2 ZERO com amostras nas duas rotas; importação e expressões confirmadas. Inspeção visual pendente.

Expansão HTTPS: três jobs opcionais Blackbox, total de 17 jobs/24 targets esperados no perfil HTTPS e 16 regras. Ver documentação do componente. Regressão pendente.

Regressão 24/11/2026 22:01 (-03:00), commit abf20a0: 415 PASS, zero FAIL, 3 GAP; 17 jobs, 24 targets UP, 16 regras saudáveis/inativas. As duas sondas HTTPS retornaram probe_success=1, HTTP 200, probe_http_ssl=1, validade restante da cadeia 59,86 dias. Durações pontuais: 0,271927 s (tls-health) e 0,0102276 s (auth/health). Blackbox sem portas publicadas, cinco registros Loki em 30 minutos. Os 102 painéis anteriores permaneceram importados, com 102 consultas por duas rotas e 20 resultados NO_DATA. Teste independente OpenSSL híbrido PASS. Não demonstra disponibilidade externa, todas as réplicas auth, disparo efetivo dos alertas ou renderização visual.
O monitoramento do autoscaler no host utiliza o job node-exporter e o textfile collector (sem novo job). Consulte a documentação de escalabilidade. Regressão de decisões e atuação ainda pendentes.
