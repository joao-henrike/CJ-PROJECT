# Concorrência e escalabilidade do CJBank

## Arquitetura

Docker Compose distribui requisições pelo gateway Nginx e DNS dinâmico. Cada réplica FastAPI tem um worker Uvicorn assíncrono. A escala horizontal é a unidade de paralelismo de CPU e preserva métricas por processo. Não use vários workers sem adaptar o coletor Prometheus multiprocess e recalcular pools. Bcrypt e assinatura de recibos já são deslocados para threads; não alteramos custo bcrypt, política TLS, MFA ou limites de segurança do firewall.

O limite HTTP por réplica rejeita excesso com HTTP 503 antes da lógica de negócio e Retry-After: 1; health e métricas não consomem esse limite. Não faça retry automático de transferências sem uma chave de idempotência estável e reconciliação do estado após timeout. O pool aguarda por prazo configurável na aquisição; não expira uma transação SQL aberta por esse prazo. O banco continua único, com locks em ordem determinística, transações ACID e constraints de idempotência. O limite de conexão do banco precisa comportar a soma dos pools de todas as réplicas mais conexões operacionais.

## Configuração da instalação existente

Edite infra/.env preservando valores originais e acrescentando cada variável apenas uma vez. Defaults do Compose se ausentes:

| Variável | Default | Papel |
|---|---:|---|
| FRONTEND_REPLICAS | 2 | réplicas frontend |
| AUTH_REPLICAS | 2 | réplicas de autenticação |
| ACCOUNTS_REPLICAS | 2 | réplicas de contas e ledger |
| PAYMENTS_REPLICAS | 2 | réplicas de pagamentos |
| AUTH_MAX_INFLIGHT | 64 | admissão por réplica |
| ACCOUNTS_MAX_INFLIGHT | 64 | admissão por réplica |
| PAYMENTS_MAX_INFLIGHT | 64 | admissão por réplica |
| AUTH_DB_POOL_MAX_SIZE | 8 | máximo por réplica |
| ACCOUNTS_DB_POOL_MAX_SIZE | 8 | máximo por réplica |
| DB_POOL_WAIT_SECONDS | 2 | espera de aquisição padrão |

O pool potencial padrão é 32 conexões (2×8 + 2×8); não são 32 consultas simultâneas garantidas. Aumentar réplicas aumenta RAM, CPU e demanda do banco; use limites modestos e confirme capacidade do host e MariaDB antes de ajustar. Com quatro réplicas de cada um dos dois serviços que acessam o banco e pools de 8, seriam até 64 conexões de aplicação, além de Zabbix e administração. Preserve a configuração de PQC e o nome Compose.

Após git pull, execute o instalador habitual (up-cjbank-local.sh ou up-pqc.sh se esse modo estiver habilitado), e confira dc ps -a. Para recarregar o arquivo de scrape alterado, reinicie apenas Prometheus com dc restart prometheus. Não altere volumes. O autoscaler legado usa socket Docker (alto privilégio) e apenas o Compose base; não ative automaticamente no modo HTTPS/PQC. Recomenda-se escala manual declarativa até revisão do autoscaler e do orçamento de conexões.

## Métricas e critérios

Prometheus descobre os IPs de cada réplica em DNS a cada 10s. Veja /targets e use Grafana Explore:

- sum by (job) (rate(bank_http_requests_total[5m]))
- histogram_quantile(0.95, sum by (le, job) (rate(bank_http_request_duration_seconds_bucket[5m])))
- bank_http_inflight_requests / bank_http_inflight_capacity
- sum by (job) (rate(bank_http_overload_rejections_total[5m]))
- bank_db_pool_in_use / bank_db_pool_capacity
- histogram_quantile(0.95, sum by (le, job) (rate(bank_db_pool_wait_seconds_bucket[5m])))
- sum by (job) (increase(bank_db_pool_timeouts_total[5m]))
- sum by (job) (up)

Os alertas BackendAdmissionSaturation e BackendDatabasePoolTimeout identificam saturação e espera de pool. Os identificadores de instância mudam em recriações de containers; dados antigos permanecem até retenção. DNS não prova readiness; confira saúde real. O gateway/firewall continuam com limites e políticas originais. Na topologia HTTPS a firewall observa o peer da borda TLS; a limitação pode agregar clientes. Não remover controles para melhorar números.

## Validação

A suíte de CI usa banco de laboratório descartável; tem testes anteriores de transferências concorrentes, idempotência e integridade, e teste determinístico novo de admissão e recuperação de capacidade. Execute também a validação local do README. Não execute carga em Internet, ambientes de terceiros ou banco persistente. Capacidade (RPS, p95/p99, CPU, RAM, locks e erros) só deve ser declarada após ensaio controlado em instalação isolada e dimensionamento; esta entrega não comprova throughput nem alta disponibilidade do banco.

Veja também a [fase 2](ESCALABILIDADE_FASE2.md), com fila durável, índices e observabilidade de capacidade.
