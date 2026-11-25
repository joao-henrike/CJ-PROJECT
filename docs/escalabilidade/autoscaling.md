# Autoscaling

[Índice da área](README.md) · [Documentação](../README.md)

O controlador no host usa Prometheus, saúde, disponibilidade de memória e orçamento MariaDB; simulação padrão, scale-out opcional, sem scale-in automático. Não execute junto do autoscaler legado. O modo TLS deve corresponder à implantação. [Manual e comandos](evolucao.md) · [controlador](../../scripts/autoscale-local.py) · [teste](../../scripts/test-autoscale-local.py).

## Monitoramento do controlador no host

Use o controlador Python existente em modo PQC, sem ativar o container legado. O novo parâmetro `--metrics` publica um snapshot real em `infra/.autoscaler-metrics/autoscaler.prom`, por substituição atômica, via Node Exporter textfile collector. Crie o diretório antes de subir/recriar node-exporter. O volume é somente leitura no container e não contém credenciais. Não há porta, job Prometheus ou privilégio Docker adicional. O diretório fica fora do Git. O snapshot contém timestamp, conclusão do ciclo, modo, réplicas atuais/saudáveis/coletadas, recomendação, RPS, saturação (somente backends instrumentados), limites, capacidade e orçamento MariaDB. Decisões inválidas não produzem recomendação nem RPS artificial. `cycle_success=1` significa que o ciclo terminou sem exceção global, não que todas as avaliações foram válidas. O auditor exige timestamp de até 300s e avaliação válida dos quatro serviços; ausência ou idade excessiva mantém GAP. O modo observação não altera réplicas. Com `--watch`, o controlador roda em primeiro plano a cada 90s; não habilite `--apply` nesta fase. A publicação é opcional; não use o controlador legado simultaneamente. O teste de atuação real, convergência de DNS e orçamento sob carga permanece pendente. Não existe scale-in automático neste controlador.

```bash
mkdir -p infra/.autoscaler-metrics
python3 scripts/test-autoscale-local.py
sudo -v
python3 scripts/autoscale-local.py --mode pqc --sudo --metrics --max-replicas 4
```

O node-exporter deve estar atualizado antes da coleta. Consulte o timestamp em cada leitura; um arquivo antigo não comprova que o controlador está ativo. O limiar padrão permanece 20 RPS/réplica, reserva 20 conexões e mínimo de 1 GiB disponível. Estes são parâmetros conservadores de laboratório, não prova de capacidade para 16 réplicas. A primeira fase não usa tráfego sintético nem modifica contas.

### Correção de cobertura do workload

Primeira observação (commit d5206dc): 3 testes passaram; Auth e Accounts recomendaram manter 2 réplicas; Frontend e Payments ficaram SKIP por métricas incompletas. Capacidade observada: 32 conexões de pools, máximo 151, reserva 20 e MemAvailable 4362 MiB. O bloco de comandos terminou após a publicação, antes de cat/auditoria. O controlador agora fecha stdin dos subprocessos e informa a etapa da falha sem imprimir dados sensíveis. As séries HTTP por rota são criadas sob demanda; a ausência de tráfego não deve ser inferida por preencher séries ausentes com zero. O novo contador `bank_http_workload_requests_total{servico}` é inicializado em zero por processo no frontend e nos três backends e incrementado somente para respostas reais fora de /health e /metrics (inclui erros e rotas não casadas). O controlador exige contador fresco e rate calculável para cada réplica saudável; após recriação aguarde ao menos dois scrapes. A saturação exige série por réplica backend. Não há geração de tráfego nem ajuste automático nesta rodada. Rebuild dos quatro serviços necessário; validar uma implantação por vez. Testes e regressão local pendentes.
