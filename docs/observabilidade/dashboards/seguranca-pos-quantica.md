# CJ BANK — Segurança Pós-Quântica

[Catálogo](README.md) · [JSON provisionado](../../../monitoring/grafana/provisioning/dashboards/json/pqc-security.json)

UID preservado: `cjbank-pqc-security`. 24 painéis, incluindo 5 painéis de contexto. Atualização a cada 30 s; intervalo padrão de uma hora. O filtro de réplica afeta Prometheus, não o Loki nem o alerta global. Painéis nativos, sem dependências novas. Não substitui registros SQL, validação independente ou prova de TLS.

## Painéis

| Painel | Tipo | Escopo |
| --- | --- | --- |
| CJ BANK / QUANTUM SECURITY CENTER | text | Contexto operacional do dashboard. |
| Cobertura do assinador | stat | Percentual dos alvos atualmente descobertos que estão coletáveis e apresentam assinador habilitado. Não comprova réplicas ausentes da descoberta. |
| Coleta disponível | stat | Percentual dos alvos de Accounts API descobertos que respondem ao scrape. |
| Comprovantes assinados | stat | Aumento estimado do contador no intervalo selecionado. Consultas assinadas, não transações únicas. |
| Erros de assinatura | stat | Aumento estimado do contador de erros internos do assinador no intervalo. |
| Assinador desabilitado | stat | Consultas autorizadas que encontraram assinador desabilitado no período. |
| Sucesso na assinatura | stat | Signed dividido por signed + error + disabled. Sem eventos significa taxa indefinida, não 100%. |
| Operações criptográficas · por resultado | timeseries | Taxa por segundo dos contadores internos, agregando somente réplicas selecionadas. |
| Cobertura e coleta · histórico | timeseries | O denominador utiliza apenas alvos conhecidos pelo Prometheus naquele instante. |
| 01 · Estado criptográfico | text | Contexto operacional do dashboard. |
| ML-DSA-65 · estado por réplica | state-timeline | Série do gauge do assinador. Ausência de amostra não significa desabilitação. |
| Scrape · estado por réplica | state-timeline | Histórico de up. Inativo indica falha de coleta, não necessariamente indisponibilidade de toda API. |
| Assinaturas por réplica | timeseries | Taxa de recibos assinados por instância, para detectar distribuição desigual. |
| Falhas e desabilitação por réplica | timeseries | Taxa de eventos internos não assinados; legenda identifica alvo e resultado. |
| 02 · Desempenho | text | Contexto operacional do dashboard. |
| Latência HTTP · P50 / P95 / P99 | timeseries | Quantis aproximados dos histogramas HTTP das duas rotas PQC, incluindo respostas com erro. |
| Tráfego HTTP por rota | timeseries | Métricas HTTP do Accounts API com rótulos normalizados, sem identificadores de transação. |
| Respostas HTTP · códigos de status | timeseries | Inclui 401, 403, 404, 503 e outros quando realmente observados; não equivale a eventos do assinador. |
| P95 HTTP por réplica | timeseries | Latência aproximada por instância para as rotas PQC. |
| 03 · Eventos e alertas | text | Contexto operacional do dashboard. |
| Erros internos · sinal operacional | timeseries | Contadores de erro e desabilitação no período móvel de 5 minutos. Alertas são avaliados separadamente pelo Prometheus. |
| Alerta global · PQCReceiptSigningErrors | timeseries | ALERTS mostra a regra existente apenas quando pending/firing; lacuna significa ausência de série, não verificação de entrega de alertas. |
| Registro de falhas do assinador | logs | Loki: apenas evento explícito pqc_receipt_error, que não inclui conteúdo do comprovante ou chave. |
| 04 · Escopo e evidências | text | Contexto operacional do dashboard. |

## Validação operacional

- Execute `python3 scripts/validate-grafana-provisioning.py` e abra o dashboard pela UID existente.
- Confira os alvos `accounts-api` em Prometheus; a descoberta não implica presença de todas as réplicas esperadas.
- Sem eventos, a taxa de sucesso não é definida. Ausência de série não é zero. A contagem `increase` é estimada e desconta reinícios de contador.
- O painel de latência mede a solicitação HTTP, não o tempo isolado do ML-DSA.
- Execute `bash scripts/test-pqc-tls.sh` para comprovar a negociação híbrida. O overlay permite fallback clássico; o painel não mede handshakes. O teste Pix real cria dados fictícios e exige consentimento do operador.

Referências de visualização: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/ ; https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/ ; https://prometheus.io/docs/prometheus/latest/querying/functions/ .
