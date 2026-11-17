# Catálogo de métricas principais

[Dashboards e consultas](dashboards/README.md) · [Métricas comuns](../../apps/backend/common/aurora_common/metrics.py) · [Pool](../../apps/backend/common/aurora_common/db.py)

| Métrica | Semântica |
| --- | --- |
| bank_http_requests_total | Contador HTTP por serviço, rota, método e status |
| bank_http_request_duration_seconds | Histograma de latência |
| bank_http_inflight_requests | Trabalhos HTTP admitidos em execução |
| bank_http_inflight_capacity | Limite de admissão por réplica |
| bank_http_overload_rejections_total | Rejeições de sobrecarga |
| bank_db_pool_in_use | Conexões de aplicação ocupadas |
| bank_db_pool_capacity | Limite por réplica |
| bank_db_pool_wait_seconds | Histograma de espera por aquisição |
| bank_db_pool_timeouts_total | Prazos excedidos na aquisição |
| bank_transfers_total | Transferências, por resultado |
| bank_payments_total | Pagamentos, por resultado |
| bank_login_attempts_total | Tentativas de login, por resultado |
| bank_scheduled_jobs_processed_total | Agendamentos contabilizados pelo worker |
| bank_scheduled_worker_errors_total | Erros de ciclos do worker |
| cjbank_pqc_receipt_enabled | Assinador habilitado no alvo |
| cjbank_pqc_receipts_total | Consultas de assinatura por resultado |
| up | Saúde do scrape, não de todas as funções bancárias |

Não confundir contadores, gauges e histogramas. Agregue por serviço e réplica de acordo com a pergunta; use as consultas reais do catálogo de dashboards. Ausência de série não comprova ausência de falhas.
