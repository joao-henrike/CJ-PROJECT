# Zabbix — monitoramento do MariaDB do CJ Bank

## Escopo

O Zabbix complementa Prometheus/Grafana/Loki/Alloy com métricas do MariaDB transacional da aplicação. O banco de histórico e configuração do próprio Zabbix continua sendo um PostgreSQL separado (`zabbix-db`); essa instância não é usada pelo backend bancário.

## Componentes e redes

- `zabbix-db`: PostgreSQL 16 exclusivo do Zabbix, com volume `zabbix_db_data` e rede `zabbix_net`.
- `zabbix-server` e `zabbix-web`: Zabbix 7.4.16; a UI está publicada apenas em `127.0.0.1:8082`.
- `zabbix-agent2`: agente 7.4.16 conectado a `zabbix_net` e `data_net`. Não publica portas no host.
- `db`: MariaDB 11.4 da aplicação, isolado em `data_net`; a porta de depuração opcional é `127.0.0.1:3307`.
- `zabbix-bootstrap`: importa o template oficial MySQL/MariaDB, provisiona o host `bank-db-mariadb` e configura o usuário read-only do Grafana.

`zabbix-server` não participa de `data_net`. Apenas o Agent 2 consulta o MariaDB, usando `zbx_monitor` com privilégios de monitoramento e sem permissões de escrita. O banco do Zabbix permanece separado em `zabbix_net`.

## Template e credenciais

O template versionado é o **MySQL by Zabbix agent 2**, importado da linha 7.4 oficial do Zabbix. Ele usa a conexão `tcp://db:3306` e as macros `{$MYSQL.USER}`, `{$MYSQL.PASSWORD}` e `{$MYSQL.DSN}`. O usuário de monitoramento é criado pelos scripts `db/mariadb/003_zabbix_monitor.sh` durante a primeira inicialização de um volume MariaDB vazio.

Configure em `infra/.env` quatro segredos distintos:

- `ZABBIX_DB_PASSWORD`: senha do PostgreSQL dedicado ao histórico/configuração do Zabbix.
- `ZABBIX_ADMIN_PASSWORD`: credencial administrativa da UI/API Zabbix.
- `ZABBIX_GRAFANA_PASSWORD`: senha do usuário de leitura `grafana_reader` no Zabbix.
- `ZABBIX_MARIADB_MONITOR_PASSWORD`: senha hexadecimal usada por `zbx_monitor` no MariaDB transacional.

Gere valores independentes com `openssl rand -hex 32`. Nunca versione `infra/.env` nem copie os segredos para logs ou documentação. Os scripts de inicialização do MariaDB só executam quando o volume é criado; mudanças de senha posteriores precisam ser aplicadas no banco já inicializado e no ambiente.

## Histórico de correção do bootstrap (14/11/2026)

O operador encontrou `Zabbix API host.update failed: Invalid params. Interface is linked to item "Size of database banco_aurora" on "Banco Aurora - MariaDB"`. A API Zabbix rejeitou a tentativa de substituir interfaces que já estavam associadas a itens de monitoramento. **No Debian**, a retirada de `"interfaces": interfaces` do payload `host.update` em `monitoring/zabbix/bootstrap.py` (mantendo a interface no payload `host.create`) permitiu a conclusão do bootstrap. Os logs confirmaram `Updated monitored host: bank-db-mariadb`, `Provisioned the least-privilege grafana_reader account` e `Zabbix bootstrap completed`.

**Rastreabilidade importante:** na consulta da `main` em 14/11, o código publicado ainda continha `"interfaces": interfaces` dentro do `host.update`. Assim, **essa correção permanece somente evidenciada no ambiente local do operador**, e deve ser integrada/testada em um PR separado antes de afirmar que o procedimento de redeploy funciona sem ela.

Para consultar o status sem alterar o banco:

```bash
sudo docker logs --tail=150 cj-project-main-local-zabbix-bootstrap-1
sudo docker inspect cj-project-main-local-zabbix-bootstrap-1 \
  --format '{{.State.Status}} / exit={{.State.ExitCode}}'
```

Um container de bootstrap `Exited (0)` significa execução concluída com sucesso (não deve ficar Running indefinidamente). Nunca apague volumes de Zabbix/MariaDB para tentar resolver erro de `host.update`. O frontend web HTTPS em `https://cjbank.com` é separado da UI Zabbix `http://127.0.0.1:8082`; esta última permanece apenas local.

## Inicialização e verificação

Execute na raiz do clone:

~~~bash
docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml ps
sudo docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=100 zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap grafana
~~~

Espere o `zabbix-bootstrap` encerrar com código zero. O provisionamento garante o template e host; os itens podem precisar de alguns intervalos de coleta antes de mostrar valores recentes.

- Zabbix: [http://127.0.0.1:8082](http://127.0.0.1:8082)
- Grafana: [http://127.0.0.1:3001](http://127.0.0.1:3001)
- Saúde do datasource Zabbix: `GET /api/datasources/uid/zabbix/health` com credenciais administrativas do Grafana.

Para verificar a coleta, abra **Monitoring → Hosts → Banco Aurora - MariaDB** e confira se os itens do template estão habilitados e recebendo valores. Um datasource saudável confirma que o Grafana consegue consultar a API do Zabbix, mas não prova sozinho que todos os itens MariaDB estão coletando.

## Limites conhecidos

- O ambiente é um laboratório de nó único; não há replicação/failover automático do MariaDB.
- A disponibilidade de métricas depende do plugin MySQL do Agent 2 e dos privilégios de `zbx_monitor`.
- O template Zabbix não cria um dashboard dedicado. O dashboard geral do Grafana usa Prometheus e Loki.
- O PostgreSQL do serviço `zabbix-db` é independente do banco transacional MariaDB e não deve ser removido como parte da migração do banco do CJ Bank.

Template oficial upstream: https://github.com/zabbix/zabbix/blob/release/7.4/templates/db/mysql_agent2/template_db_mysql_agent2.yaml

## Diagnóstico detalhado da auditoria

Para inventariar somente o Zabbix, sem repetir consultas Grafana ou executar testes ativos:

```bash
python3 scripts/auditoria-cjbank-total.py --zabbix-only
```

O modo registra IDs de itens, templates, interfaces, regras de descoberta e dependências das triggers problemáticas, sem imprimir credenciais nem argumentos arbitrários de conexão. Para incluir esses detalhes na auditoria completa, use `--zabbix-detail`. O diagnóstico não altera templates, itens, triggers, interfaces ou dados históricos. A classificação de recursos opcionais requer confirmação de escopo e configuração real; não desabilite triggers apenas para zerar a contagem de falhas.

## Migração explícita do escopo local (24/11/2026)

Inventário: 43 itens do template Linux no Zabbix server (41 sem histórico), 11 itens internos opcionais sem suporte, dez triggers inválidas. Host Linux via Node Exporter, containers via cAdvisor, saúde interna via Zabbix. A migração desabilita apenas os itens, LLD e triggers locais fora do escopo, após validar cobertura independente, origem, dependências e processos/configuração. Não altera templates nem exclui histórico; retenção normal continua aplicável. Mantém SNMP poller (distinto de SNMP trapper). Interface sem consumidores é informativa, não saudável. LLD MariaDB não suportada continua em revisão. Snapshot local registra estados anteriores sem credenciais. Reavalie e reative os itens quando os respectivos recursos forem habilitados. Não é migração automática em novas instalações.

```bash
sudo -v
python3 scripts/auditoria-cjbank-total.py --zabbix-only --apply-zabbix-scope
```

### Resultado aplicado no ambiente local

A auditoria de 24/11/2026 às 21:23 (-03:00) registrou os sete prechecks aprovados e 82 estados alterados: 43 itens Linux, 11 itens opcionais, 3 LLD e 25 triggers. Nenhum objeto excluído. Zabbix Server: 63 itens com PASS, 4 masters sem histórico por design e 54 desabilitados. MariaDB: 56 PASS, 1 master sem histórico. Resultado especializado sem FAIL, dois REVIEW (replication discovery e buffer pool baixo). A interface do servidor permanece cadastrada e indisponível, porém sem consumidores habilitados. Snapshot local deve ser preservado. O escopo não é automaticamente aplicado a novos volumes. Auditor acrescenta valores numéricos do buffer pool e consulta read-only de canais de replicação com o usuário monitor; não altera memória, privilégios ou replicação.

### Regressão global de 24/11/2026 (21:26 -03:00)

Commit e1395bc: zero FAIL, 302 PASS no auditor global; 56 itens MariaDB e 63 itens internos Zabbix com PASS. Escopo preservado após recriação de MITRE e Prometheus. Buffer pool: utilização 7,13757%, eficiência 99,3057%, 1,78361 consultas/s e contador de espera por página livre igual a zero. Baixa utilização permanece alerta real; nenhuma alteração de memória ou limiar. Consulta de replicação com usuário monitor retornou exit 1, não comprova ausência de canais. A próxima auditoria distingue falha de conexão e erro SQL mediante SELECT 1 e código numérico do MariaDB, sem imprimir credenciais nem conceder privilégios.

### Diagnóstico do MariaDB de 24/11/2026, 21:32 (-03:00)

SELECT 1 com zbx_monitor passou. SHOW ALL SLAVES STATUS retornou erro 1227 (privilégio insuficiente). MariaDB 11.4 requer REPLICA MONITOR para consultar o estado de réplicas; REPLICATION CLIENT não é suficiente. Fonte: https://mariadb.com/docs/server/reference/sql-statements/administrative-sql-statements/show/show-replica-status. Nenhum privilégio foi alterado nesta rodada. O ambiente foi projetado como nó único; ausência efetiva de canais ainda deve ser verificada por consulta administrativa somente leitura. Buffer pool 7,13757% ocupado, eficiência 99,3086%, 1,73035 consultas/s, espera por páginas livres zero. Alerta de baixa utilização mantido.

## PostgreSQL exporter (expansão)

O PostgreSQL 16 exclusivo do Zabbix recebe o exporter upstream v0.21.1, fixado por tag. O serviço one-shot postgres-monitor-init usa a credencial administrativa existente somente no bootstrap, cria a conta dedicada cjbank_pg_exporter sem superusuário e concede pg_monitor (metadados e estatísticas de monitoramento). A senha aleatória fica em volume separado, arquivo 0440, sem publicação de porta, e é lida por --datasource.pass-file. A conexão SQL usa a rede zabbix_net sem TLS (laboratório local; não expor a rede). A configuração não concede acesso explícito a tabelas da aplicação nem habilita o coletor de texto SQL. Não remover o volume de credencial. O setup reutiliza a senha do volume e sincroniza somente a conta dedicada, recusando atributos administrativos inesperados. A inicialização e o acesso SQL ainda requerem validação local; não reinicia o banco. Fonte: https://www.postgresql.org/docs/16/predefined-roles.html e https://github.com/prometheus-community/postgres_exporter/tree/v0.21.1.

### Correção do bootstrap PostgreSQL

Na primeira implantação de 41f90f4, o Compose interpretou as variáveis shell do comando YAML como variáveis do host e o init falhou antes de executar SQL, com `can't create : nonexistent directory`. O volume de credencial já foi criado e deve ser reutilizado. A lógica foi movida para [postgres-monitor-init.sh](postgres-monitor-init.sh), montada somente leitura e executada por /bin/sh, sem interpolação Compose. O init mantém os mesmos controles de privilégios e credencial; não recria o banco. Valide `sh -n monitoring/zabbix/postgres-monitor-init.sh` e `docker compose ... config --quiet` antes de executar. A implantação corrigida aguarda regressão local.

### Homologação da coleta PostgreSQL (24/11/2026 21:40 -03:00)

Commit 31f16cf: bootstrap exit 0, conta dedicada conectou, exporter 1/1 UP, pg_up=1, quatro famílias pg_stat_database com uma série cada para datname=zabbix, 6.569 séries inventariadas no job, 8 registros Loki. Prometheus 13 jobs/17 targets UP/13 regras saudáveis. Auditoria global 317 PASS, zero FAIL, 5 GAP. Não houve recriação do PostgreSQL nem alteração dos privilégios MariaDB. As cinco métricas essenciais foram aprovadas; demais famílias não foram verificadas individualmente. Novo dashboard PostgreSQL aguarda regressão.
