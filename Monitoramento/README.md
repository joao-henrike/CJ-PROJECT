# Monitoramento — Banco Aurora

Documentação das atividades de monitoramento realizadas no Projeto Integrador, usando **Zabbix, Grafana, Prometheus**, cAdvisor, node-exporter, Loki e Alloy.

> **Escopo:** registro técnico do laboratório. Os arquivos executáveis e o dashboard provisionado pertencem à estrutura mais recente da branch `main` do repositório CJ-PROJECT. Esta pasta documenta o trabalho na branch `Alisson`, sem substituir as configurações nem alterar o banco MariaDB.

## 1. Arquitetura e ferramentas

| Ferramenta | Função no laboratório |
| --- | --- |
| Prometheus | Coleta métricas HTTP dos serviços bancários e métricas de infraestrutura, em geral a cada 15 segundos. |
| Grafana | Exibe dashboards com fontes Prometheus, Zabbix e Loki. |
| Zabbix Server 7.4 | Gerencia o monitoramento especializado do MariaDB. |
| Zabbix Agent 2 | Coleta informações do MariaDB por meio do plugin MySQL/MariaDB. |
| PostgreSQL do Zabbix | Armazena a configuração e o histórico do Zabbix; não é o banco bancário. |
| cAdvisor | Coleta consumo de CPU e memória dos containers Docker. |
| node-exporter | Coleta métricas do sistema hospedeiro. |
| Loki e Alloy | Coletam, armazenam e permitem consultar logs dos containers. |
| Alertmanager | Recebe e organiza alertas gerados pelas regras do Prometheus. |

Endereços locais do laboratório: Grafana `http://localhost:3001`, Prometheus `http://localhost:9090`, Zabbix `http://localhost:8082`, Alertmanager `http://localhost:9093`.

Os quatro serviços de aplicação observados pelo Prometheus são `frontend`, `auth-service`, `accounts-api` e `payments-service`.

## 2. Zabbix — configuração e resolução de problemas

Foi utilizado um stack Docker Compose com `zabbix-db`, `zabbix-server`, `zabbix-web`, `zabbix-agent2` e um processo de inicialização `zabbix-bootstrap`.

### Problema encontrado

Na primeira tentativa, o Zabbix exibia apenas o host padrão `Zabbix server`. O processo `zabbix-bootstrap` terminava com código 1 durante a importação do template oficial, com erro de tempo esgotado na API:

```text
Zabbix API transport failed for configuration.import: timed out
```

A requisição HTTP em `monitoring/zabbix/bootstrap.py` estava limitada a 20 segundos. No ambiente local, a importação do template levou mais tempo.

### Correção aplicada no laboratório

Foi feito backup do script e aumentado o timeout para 120 segundos:

```bash
cp monitoring/zabbix/bootstrap.py monitoring/zabbix/bootstrap.py.bak
sed -i 's/timeout=20/timeout=120/' monitoring/zabbix/bootstrap.py
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --no-deps --force-recreate zabbix-bootstrap
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=100 zabbix-bootstrap
```

A execução posterior confirmou:

```text
Zabbix API is ready (version 7.4.16)
Imported/updated official template: MySQL by Zabbix agent 2
Created monitored host: bank-db-mariadb
```

Na interface **Data collection > Hosts**, o host **Banco Aurora - MariaDB** passou a aparecer com a interface `zabbix-agent2:10050`, template `MySQL by Zabbix agent 2` e indicador de disponibilidade do agente verde.

**Limite da evidência:** agente disponível não garante que todas as consultas SQL do template tenham retornado dados. Para validar, consultar **Monitoring > Latest data** e conferir os itens MySQL/MariaDB, seus horários e eventuais erros. O host padrão `Zabbix server` apareceu com disponibilidade vermelha em uma das verificações, sem invalidar a conectividade do host MariaDB.

### Cuidados

- O MariaDB bancário e o PostgreSQL do Zabbix usam volumes distintos.
- A coleta SQL deve utilizar a conta de monitoramento `zbx_monitor`, com permissões restritas.
- Nunca publicar `infra/.env`, credenciais ou dados de clientes.
- Não executar `docker compose down -v` nem recriar volumes para corrigir problemas de monitoramento.

## 3. Prometheus — verificações realizadas

Na página `http://localhost:9090`, a consulta `up` mostrou os quatro jobs bancários com valor `1`, além de Prometheus, cAdvisor e node-exporter.

```promql
up{job=~"frontend|auth-service|accounts-api|payments-service"}
```

Interpretação: `1` significa que o Prometheus conseguiu coletar o endpoint de métricas; `0` significa falha no scrape. Isso não comprova, isoladamente, a disponibilidade de todas as operações de negócio.

Também foram verificadas séries de histogramas HTTP, por exemplo `bank_http_request_duration_seconds_bucket`, com labels `servico`, `metodo`, `rota` e `status`.

A consulta abaixo foi testada para identificar taxas de respostas HTTP 4xx/5xx por serviço e código:

```promql
sum by (job, status) (
  rate(bank_http_request_duration_seconds_count{
    job=~"auth-service|accounts-api|payments-service|frontend",
    status=~"[45].."
  }[5m])
)
```

Nos testes apareceram respostas **401** no `auth-service` e **422** no `accounts-api` e `payments-service`. Esses códigos indicam, respectivamente, falhas de autorização/autenticação e requisições não processáveis; não são automaticamente evidência de indisponibilidade do serviço.

## 4. Grafana — dashboard criado e seus nove painéis

O projeto principal possui o dashboard provisionado **Banco Aurora — Visão Geral (v0.1)**, definido em:

```text
monitoring/grafana/provisioning/dashboards/json/overview.json
```

Os **nove painéis** verificados nesse arquivo são:

| Nº | Painel | Fonte | O que mostra |
| --- | --- | --- | --- |
| 1 | Disponibilidade dos canais digitais | Prometheus | Percentual de jobs bancários com scrape disponível. |
| 2 | Serviços no ar (up=1) | Prometheus | Quantidade dos quatro serviços respondendo ao scrape. |
| 3 | % de transferências com sucesso (5m) | Prometheus | Percentual de transferências bem-sucedidas na janela de 5 minutos. |
| 4 | Taxa de logins malsucedidos | Prometheus | Tentativas de login com falha por segundo. |
| 5 | Taxa de requisições por serviço | Prometheus | Volume de requisições HTTP por segundo, por serviço. |
| 6 | Tempo médio de resposta da API (accounts-api) | Prometheus | Latência média de requisições da API de contas. |
| 7 | CPU por contêiner | Prometheus / cAdvisor | Uso de CPU dos containers. |
| 8 | Memória por contêiner | Prometheus / cAdvisor | Memória consumida pelos containers. |
| 9 | Logs recentes (containers descobertos pelo Alloy) | Loki / Alloy | Logs coletados dos containers. |

O dashboard provisionado tem **atualização automática a cada 10 segundos** e intervalo inicial de visualização de **1 hora**.

### Painel de erros HTTP trabalhado durante a atividade

Além dos nove painéis acima, foi montada e visualizada no Grafana uma consulta para **Erros HTTP por Serviço (4xx/5xx)**, separando as séries por serviço e status. Os testes mostraram séries 401 e 422, inclusive no gráfico temporal. Esse painel foi editado na interface do Grafana, mas **não consta entre os nove painéis do arquivo `overview.json` consultado**; portanto não deve ser apresentado como uma alteração já versionada no dashboard original.

### Por que o Grafana não salvava o painel?

O dashboard original é **provisionado a partir de um JSON**, e o Grafana exibiu a mensagem de que ele não poderia ser salvo pela interface. A interface ofereceu exportar/copiar o JSON; foi também aberta a tela de importação.

Para manter alterações permanentes, há duas opções:

1. Editar o arquivo JSON do dashboard no repositório que provisiona o Grafana.
2. Importar o JSON com **UID diferente**, criando um dashboard independente e editável.

O campo **UID** deve conter um identificador técnico único, não o título completo do dashboard. Exportar um JSON não significa que um painel tenha sido salvo automaticamente no Grafana ou no GitHub.

## 5. Outros painéis e métricas do banco de dados

O monitoramento de MariaDB pelo Zabbix é **diferente** dos indicadores financeiros da aplicação.

### Métricas técnicas do MariaDB (Zabbix)

O template oficial `MySQL by Zabbix agent 2` pode fornecer itens para construir painéis como:

| Painel sugerido | Métrica / finalidade |
| --- | --- |
| Disponibilidade do MariaDB | Verificar se o banco está acessível ao agente. |
| Uptime do MariaDB | Tempo desde a última inicialização do servidor SQL. |
| Conexões | Conexões ativas e uso de conexões. |
| Consultas por segundo | Volume de consultas processadas pelo servidor. |
| Operações e desempenho SQL | Indicadores de execução, conforme os itens disponíveis no template. |
| Tráfego e recursos do banco | Indicadores de I/O e recursos, quando expostos pela coleta. |

**Status:** o host e o template foram importados e a disponibilidade do agente foi confirmada. Não há evidência suficiente, neste registro, para afirmar que todos esses painéis específicos já foram criados ou que todos os itens SQL estão coletando corretamente.

### Métricas de negócio (Prometheus)

As séries de aplicação conhecidas incluem:

- `bank_transfers_total{status="success"}` e `bank_transfers_total{status="failed"}`: transferências por resultado.
- `bank_login_attempts_total{result="failure"}`: tentativas de login malsucedidas.
- `bank_payments_total`: contagem de pagamentos por resultado, quando disponível.
- `bank_http_requests_total`: requisições HTTP.
- `bank_http_request_duration_seconds_count` e `_sum`: quantidade e tempo acumulado das requisições.

Essas métricas sustentam o **dashboard de transações criado manualmente no Grafana**, mas não comprovam, sozinhas, quantidade de PIX, valores monetários movimentados nem totais financeiros persistidos no MariaDB. Para esses indicadores, é necessária instrumentação específica ou consultas SQL somente de leitura, com controle de acesso e proteção dos dados.

## 6. Painéis de disponibilidade e transações — critérios da atividade

### Dashboard de disponibilidade

- [x] Exibição da disponibilidade dos quatro serviços monitorados.
- [x] Tempo médio de resposta da API de contas.
- [x] Gráfico de erros HTTP 4xx/5xx testado na interface.
- [x] CPU e memória dos containers.
- [x] Atualização automática configurada no dashboard provisionado.
- [ ] Consolidar o painel de erros HTTP no JSON versionado, caso seja exigido como parte do dashboard principal.
- [ ] Definir verificações de saúde ponta a ponta para além do scrape `up`.

### Dashboard de transações

- [x] Percentual de transferências com sucesso no dashboard geral.
- [x] Indicador de falhas de autenticação.
- [ ] Confirmar e expor quantidade de PIX.
- [x] Exibir quantidade de transferências concluídas e rejeitadas no dashboard manual do Grafana.
- [ ] Expor valores monetários movimentados sem dados pessoais.
- [x] Criar gráficos de evolução temporal de transferências e pagamentos (contagem de eventos, não valores financeiros).
- [ ] Validar dependências das tarefas 22 e 33.

Não confundir um **painel** (gráfico ou indicador dentro do dashboard) com um **dashboard** (conjunto de painéis).

## 7. Alertas e próximos passos

O projeto possui regras Prometheus para indisponibilidade de serviço, alta taxa de falha em transferências, pico de autenticações malsucedidas e alto uso de CPU.

O Alertmanager recebe alertas, mas o receptor externo SMTP **não estava configurado** na configuração consultada. O envio de e-mails exige servidor SMTP, autenticação segura, destinatários e teste de entrega. Nenhuma credencial deve ser incluída no Git.

Próximas validações: conferir **Latest data** do Zabbix, testar os itens de MariaDB, consolidar o gráfico de erros HTTP no JSON desejado, instrumentar PIX/valores financeiros e testar notificações de alerta.

## 8. Referências do projeto principal

- `infra/docker-compose.yml`: serviços, redes, volumes e dependências.
- `monitoring/prometheus/prometheus.yml`: jobs e intervalos de coleta.
- `monitoring/prometheus/alert-rules.yml`: regras de alerta.
- `monitoring/grafana/provisioning/dashboards/json/overview.json`: nove painéis da visão geral.
- `monitoring/grafana/provisioning/datasources/datasources.yml`: fontes Prometheus, Loki e Zabbix.
- `monitoring/zabbix/bootstrap.py`: importação do template e criação do host.
- `monitoring/README.md`: documentação operacional completa.

**Nota de versionamento:** a alteração do timeout para 120 segundos foi aplicada no laboratório local e documentada aqui; não se afirma que ela tenha sido incorporada ao script da branch `main`. Esta pasta é documental e não copia segredos, volumes ou dados do banco.

## 9. Atualização — dashboard de transações bancárias (02/11/2026)

Foi criado e testado **na interface local do Grafana** um dashboard independente para monitoramento operacional, sugerido com o nome **Banco Aurora — Transações Bancárias**, dentro da pasta **Banco Aurora**. Não confundir com o dashboard provisionado **Banco Aurora — Visão Geral**: o dashboard de transações foi construído manualmente e **ainda não há confirmação de exportação JSON ou versionamento do seu arquivo**.

### Oito painéis configurados e verificados por capturas de tela

| Nº | Título no Grafana | Visualização | PromQL |
| --- | --- | --- | --- |
| 1 | Total de transferências | Stat | `sum(bank_transfers_total)` |
| 2 | Transferências aprovadas | Stat | `sum(bank_transfers_total{status="success"})` |
| 3 | Transferências rejeitadas | Stat | `sum(bank_transfers_total{status="failed"})` |
| 4 | Total de pagamentos | Stat | `sum(bank_payments_total)` |
| 5 | Pagamentos rejeitados | Stat | `sum(bank_payments_total{status="failed"})` |
| 6 | Evolução das transferências | Time series | Duas consultas: `sum(increase(bank_transfers_total{status="success"}[5m]))` (legenda **Aprovadas**) e `sum(increase(bank_transfers_total{status="failed"}[5m]))` (legenda **Rejeitadas**) |
| 7 | Evolução dos pagamentos | Time series | `sum(increase(bank_payments_total{status="failed"}[5m]))` (legenda **Pagamentos rejeitados**) |
| 8 | Taxa de sucesso das transferências (%) | Time series | `100 * sum(rate(bank_transfers_total{status="success"}[5m])) / sum(rate(bank_transfers_total[5m]))` |

O painel 8 utiliza unidade **Percent (0–100)**, limites de 0 a 100 e duas casas decimais. Os gráficos temporais mostram **aumento estimado em janelas móveis de cinco minutos**; `increase()` pode produzir valores fracionários por extrapolação. `rate()` representa taxa por segundo. Os indicadores Stat apresentam os valores atuais dos **contadores em memória**, não necessariamente totais históricos do MariaDB; reinícios de processo podem reinicializá-los.

**Evidências observadas durante a configuração** (instantâneos, não valores fixos): total de transferências **2.577**, aprovadas **1**, rejeitadas **2.576**; pagamentos totais **608**, rejeitados **608**. O gráfico de evolução das transferências apresentou aproximadamente **250 rejeições por janela de 5 min**, e o de pagamentos, picos próximos de **70 por janela de 5 min**. A taxa recente de sucesso ficou próxima de **0%**. Valores podem mudar com o gerador de carga. Não houve série `bank_payments_total{status="success"}` na consulta inicial, portanto não se deve afirmar que há pagamentos aprovados registrados.

Os logs do `accounts-api` e do `payments-service` exibiram repetidas rejeições com razão **saldo insuficiente** e respostas HTTP **422**. Esse comportamento exige investigação do cenário de testes; não prova, por si só, indisponibilidade nem incidente de segurança.

### Procedimento para reproduzir

No Grafana (`http://localhost:3001`), criar **New dashboard** na pasta **Banco Aurora**; adicionar cada visualização usando **Prometheus**, modo de consulta **Code**, e o PromQL correspondente. Nos gráficos com duas séries, configurar **Legend → Custom** com os nomes acima. Aplicar cada painel e salvar o dashboard. Recomenda-se exportar o JSON final e adicioná-lo ao repositório em caminho apropriado após validação, sem sobrescrever `overview.json` por engano.

## 10. Diagnóstico de indisponibilidade após reinício geral dos containers

Após o comando `sudo docker restart $(sudo docker ps -q)`, os gráficos de alguns serviços ficaram sem dados. Na consulta `up` do Prometheus, `frontend=1` e `auth-service=0`, `accounts-api=0`, `payments-service=0`, reduzindo a disponibilidade medida por scrape a **25%**.

O comando `docker ps -a` revelou que os três containers de backend estavam em **Exited (0)**, sem indicação de falha fatal nos últimos logs. Eles foram iniciados novamente por meio de `docker start`. Uma consulta posterior confirmou `accounts-api=1`, `payments-service=1` e `frontend=1`, com `auth-service=0` naquele instante (**75%**). Em seguida, o `auth-service` foi verificado como **Up (healthy)**, `running`, `OOMKilled=false`, com evento `db_connected`, `startup` na porta 3000 e logins processados. A consulta final de `up{job="auth-service"}` **não foi apresentada**; logo, não há comprovação documental de que o scrape tenha voltado a 100%.

O aviso `google_oauth_disabled` indica ausência das variáveis para login Google, não falha do login local nem necessariamente do scrape. No mesmo reinício, o Zabbix Server perdeu temporariamente a conexão com seu PostgreSQL e posteriormente registrou reconexão. Não confundir esses eventos com perda de dados do MariaDB bancário.

Comandos úteis de diagnóstico, sem alteração de dados:

```bash
sudo docker ps -a --format 'table {{.Names}}\t{{.Status}}'
curl -s 'http://localhost:9090/api/v1/query?query=up' | python3 -m json.tool
sudo docker logs --tail 60 cj-project-main-local-auth-service-1
sudo docker inspect cj-project-main-local-auth-service-1 --format 'Status={{.State.Status}} | OOMKilled={{.State.OOMKilled}}'
```

**Precaução:** não usar `docker compose down -v` para solucionar problemas de monitoramento; investigar a causa de encerramento e conferir o endpoint de métricas em `http://localhost:9090/targets`.

## 11. Avaliação da atividade — visão centralizada de segurança e disponibilidade

**Objetivo da atividade:** exibir alertas ativos, falhas de autenticação, indisponibilidades, erros críticos, eventos suspeitos e linha temporal de incidentes, incluindo incidentes simulados. Dependências declaradas: **Tasks 20, 21, 22, 23, 31 e 33**.

| Requisito | Situação documentada | Evidência / pendência |
| --- | --- | --- |
| Falhas de autenticação | Atendido para visualização de métricas | Painel de taxa de logins malsucedidos e eventos `login_attempt` com `result=failure` nos logs |
| Indisponibilidades | Atendido para visualização de scrape | Painéis `up`, percentual e quantidade de serviços monitorados; `up=0` não comprova sozinho indisponibilidade da aplicação |
| Alertas ativos | Parcial | Prometheus, Alertmanager e Zabbix instalados; ainda falta evidência de um painel consolidado com alertas em estado firing/ativos |
| Erros críticos | Parcial | Loki/Alloy e métricas HTTP; consultas 401 e 422 foram observadas, mas não são necessariamente erros críticos; requer filtro/critério explícito |
| Eventos suspeitos | Parcial | Falhas de login e rejeições de operações observadas; falta classificação, correlação e painel dedicado |
| Linha temporal dos incidentes | Pendente | Gráficos de operações existem, mas não substituem uma linha temporal de alertas/incidentes de segurança |

**Conclusão:** os dashboards de **disponibilidade** e **transações** já cobrem parte relevante da observabilidade, porém a tarefa de visão centralizada de segurança **não deve ser marcada como concluída** sem comprovar alertas ativos, erros críticos, eventos suspeitos e incidentes simulados no painel.

**Próxima entrega recomendada:** criar o dashboard **Banco Aurora — Segurança e Incidentes**, com painéis de alertas ativos (Prometheus/Alertmanager e, se disponível, Zabbix), falhas de login, serviços com scrape indisponível, erros críticos, eventos suspeitos e linha temporal de incidentes. Validar com simulações controladas e evidências das Tasks 20, 21, 22, 23, 31 e 33. Nenhum desses painéis adicionais é declarado como implementado nesta atualização.

## 12. Estado do versionamento

Este README registra o trabalho realizado e as evidências vistas na interface. **Não inclui exportação dos dashboards manuais do Grafana**, arquivos de configuração executáveis novos, credenciais, volumes, dados bancários ou evidências de incidentes ainda não testados. Para tornar o dashboard manual reproduzível por provisionamento, será necessário exportar seu JSON e versioná-lo separadamente.
