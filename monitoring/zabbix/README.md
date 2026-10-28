# Integração Zabbix — Banco Aurora

## Escopo

A matriz consolidada e os limites atuais estão em [docs/current-state.md](../../docs/current-state.md).

Esta integração acrescenta o Zabbix ao Docker Compose sem substituir o Prometheus, Grafana, Loki ou Alloy. A prioridade é o PostgreSQL transacional do laboratório. O datasource Zabbix é provisionado no Grafana, mas esta integração não cria um dashboard Zabbix próprio. O dashboard geral Banco Aurora — Visão Geral (v0.1), baseado em Prometheus e Loki, já é provisionado separadamente em `monitoring/grafana/provisioning/dashboards/json/overview.json`. Consulte também o [guia central de monitoramento](../README.md).

## Componentes e limites de rede

- `zabbix-db`: PostgreSQL 16 dedicado ao histórico/configuração do Zabbix, com volume `zabbix_db_data`.
- `zabbix-server`: Zabbix Server 7.4.16; acessa apenas `zabbix_net`.
- `zabbix-web`: interface/API na porta local `127.0.0.1:8082`; conecta-se ao Server e ao banco dedicado.
- `zabbix-agent2`: agente oficial 7.4.16, conectado a `zabbix_net` e `data_net`; não publica porta no host. A senha PostgreSQL é definida como macro secreta no Zabbix e não é gravada no arquivo de configuração do agente.
- `zabbix-db-monitor-setup`: job idempotente que cria/atualiza o papel de monitoramento no PostgreSQL do app, inclusive em volumes existentes.
- `zabbix-bootstrap`: importa template, cria o host e provisiona o usuário de leitura para Grafana via JSON-RPC API.
- Grafana: instala e habilita o app plugin Zabbix 6.10.1, provisiona a fonte de dados `zabbix`; não há dashboard Zabbix provisionado.

`zabbix_net` é interna (`172.30.60.0/24`). O banco da aplicação fica em `data_net`, também interna. O Zabbix Server não participa da rede de dados do banco da aplicação: somente Agent 2 consulta o PostgreSQL, usando o usuário `zbx_monitor` com o papel `pg_monitor`. Não conceda permissões de escrita a esse usuário.

## Métricas observadas

O template upstream **PostgreSQL by Zabbix agent 2** fornece descoberta e itens para estatísticas de conexão e sessão, saturação de conexões, commits/rollbacks, deadlocks, locks, cache hit, leitura/escrita, buffers/checkpoints, arquivos temporários, consultas lentas/execução de queries, WAL e estado de arquivamento, conforme as métricas disponíveis na versão do PostgreSQL. Métricas de host e containers continuam no node-exporter/cAdvisor + Prometheus; os eventos HTTP/transferências da aplicação permanecem no Prometheus; os logs permanecem no Loki.

O banco de laboratório não tem replicação Multi-AZ. Portanto, não se assume que métricas de replicação estejam ativas nem se promete failover automático.

## Segredos

O arquivo real `infra/.env` deve conter quatro segredos únicos:

- `ZABBIX_DB_PASSWORD`: banco de dados próprio do Zabbix.
- `ZABBIX_ADMIN_PASSWORD`: credencial administrativa para a UI. Na primeira inicialização, o bootstrap troca a senha padrão inicial.
- `ZABBIX_GRAFANA_PASSWORD`: senha do usuário Zabbix `grafana_reader`, com permissões de leitura apenas dos grupos monitorados.
- `ZABBIX_PG_MONITOR_PASSWORD`: senha do papel PostgreSQL `zbx_monitor`.

Gere cada valor em separado com `openssl rand -hex 32`. Nunca registre ou compartilhe o conteúdo do arquivo `.env`. O bootstrap precisa conseguir autenticar-se como `Admin`; se um volume existente tiver uma senha administrativa diferente da variável, atualize `ZABBIX_ADMIN_PASSWORD` para a credencial efetiva e rode novamente.

## Ativação

A partir da raiz do clone:

~~~bash
docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=100 zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap grafana
~~~

A primeira inicialização cria o schema e pode levar alguns minutos. O container `zabbix-bootstrap` deve terminar com código zero e registrar que criou/atualizou o template/host e o usuário `grafana_reader`.

- Zabbix: [http://127.0.0.1:8082](http://127.0.0.1:8082)
- Grafana: [http://127.0.0.1:3001](http://127.0.0.1:3001)
- Health do datasource no Grafana: `GET /api/datasources/uid/zabbix/health` com credenciais administrativas do Grafana.

A coleta do host pode levar um intervalo adicional após o bootstrap; verifique Monitoring → Hosts → `Banco Aurora - PostgreSQL` e a disponibilidade dos itens do template. Se falhar, consulte primeiro os logs de `zabbix-agent2`, `zabbix-server` e `zabbix-bootstrap`.

## Template upstream

Template mantido pelo Zabbix, importado sem dashboards:
https://github.com/zabbix/zabbix/blob/release/7.4/templates/db/postgresql_agent2/template_db_postgresql_agent2.yaml

A automação importa e atualiza itens, regras de descoberta e triggers do template oficial, sem apagar objetos ausentes do arquivo. O template upstream não contém dashboards. A integração Zabbix não provisiona um dashboard Zabbix próprio; o dashboard geral do Grafana continua sendo provisionado separadamente em `monitoring/grafana/provisioning/dashboards/json/overview.json` e usa Prometheus e Loki.
