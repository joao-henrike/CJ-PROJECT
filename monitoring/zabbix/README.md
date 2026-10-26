# Zabbix — disponibilidade e alertas sobre logs

## Objetivo e divisão de responsabilidades

O Zabbix foi adicionado à stack Docker Compose sem substituir as ferramentas já existentes. Cada componente continua com uma função distinta:

| Componente | Responsabilidade |
|---|---|
| Prometheus | Métricas numéricas da aplicação, infraestrutura e PostgreSQL, além de regras de alerta baseadas em métricas. |
| postgres-exporter | Consulta estatísticas do PostgreSQL usando a role restrita `prometheus_exporter`/ `pg_monitor` e as expõe em HTTP `:9187/metrics`. |
| Grafana Alloy | Descobre os containers Docker e envia os logs de stdout/stderr ao Loki. |
| Loki | Mantém as linhas de log consultáveis para investigação e análise. |
| Zabbix Agent 2 | Faz verificações de disponibilidade e consulta o Loki com LogQL. Envia ao Zabbix somente contagens agregadas por categoria. |
| Zabbix Server/Web | Mantém os itens, histórico, condições de disparo e interface operacional. |

**Prometheus não armazena linhas de log**, pois é uma plataforma de métricas. O caminho dos logs é Alloy → Loki; o Zabbix lê agregações de Loki e gera sinais/alertas. As linhas completas permanecem no Loki para consulta no Grafana.

O PostgreSQL também envia eventos operacionais para stdout/stderr, coletados pelo Alloy: conexões, desconexões, esperas por locks e checkpoints. Logs de erros/deadlocks permanecem disponíveis para investigação. Não habilitamos registro de todas as instruções SQL porque elas podem conter dados sensíveis; use auditoria de banco específica e com política de mascaramento se esse requisito existir.

## Primeiro acesso

A interface web do Zabbix é publicada somente no loopback do host:

- URL: [http://localhost:8082](http://localhost:8082)
- Usuário: `Admin`
- Senha: valor de `ZABBIX_ADMIN_PASSWORD` em `infra/.env`

Na primeira inicialização, o serviço one-shot `zabbix-db-init` importa o schema e os dados iniciais do Zabbix no MySQL; o Compose só inicia `zabbix-server` após esse job concluir com sucesso. Isso evita que o servidor e a interface consultem um banco parcialmente inicializado. Em seguida, o serviço de bootstrap espera a API do Zabbix, troca a senha padrão por `ZABBIX_ADMIN_PASSWORD` e cria o grupo `Banco Aurora`, o host `Banco-Aurora-Logs`, os itens ativos e as triggers. Não há usuário/senha de monitoramento real versionado no repositório.

Configure estes segredos obrigatórios em `infra/.env` antes de iniciar a stack:

- `ZABBIX_DB_PASSWORD`: senha do usuário MySQL `zabbix`.
- `ZABBIX_DB_ROOT_PASSWORD`: senha administrativa do MySQL exclusivo do Zabbix.
- `ZABBIX_ADMIN_PASSWORD`: senha do usuário da interface `Admin`, com pelo menos 24 caracteres.
- `DB_EXPORTER_PASSWORD`: senha do usuário PostgreSQL `prometheus_exporter`.

Gere valores independentes. Não reutilize segredos entre o banco transacional, o banco de monitoramento, o administrador do MySQL e a interface web.

## O que é monitorado

O Agent 2 envia um valor numérico por item, a cada 60 segundos. As contagens de log consultam uma janela móvel de cinco minutos, agregada em Loki:

| Categoria | Critério da trigger | Prioridade |
|---|---|---|
| Disponibilidade de serviços | O healthcheck HTTP/TCP retorna indisponível. | Alta para serviços transacionais; média para os demais. |
| Loki | Loki deixa de responder em `/ready`. | Alta. |
| Ingestão de logs | Nenhuma entrada de container recebida em Loki nos últimos cinco minutos. | Média; detecta possível interrupção do pipeline, não apenas indisponibilidade do endpoint. |
| Erros críticos | Uma ou mais linhas de log combinam com `error`, `fatal`, `critical`, panic, traceback, OOM ou padrões equivalentes. | Média. |
| Banco de dados | Logs indicam falha de conexão, deadlock, SQLSTATE ou erro PostgreSQL. | Alta. |
| HTTP 5xx | Logs de aplicação/proxy indicam resposta 5xx ou falha de upstream. | Média. |
| Falhas de autenticação | Mais de 20 falhas detectadas na janela de cinco minutos. | Aviso. |
| Falhas transacionais | Mais de 20 sinais de falha de transferência/pagamento na janela. | Aviso. |
| Sinais de segurança | Mais de 10 sinais como rate limit, 401/403/429, token inválido ou bloqueio na janela. | Média. |
| Agent 2 | Não recebe o heartbeat `agent.ping` por cinco minutos. | Alta. |

Um item adicional conta todas as entradas do Loki nos últimos cinco minutos; zero entradas dispara uma trigger de possível quebra da ingestão. Os padrões de texto são heurísticas e devem ser revistos caso os formatos de log mudem. Falhas legítimas, como saldo insuficiente, também podem gerar sinais transacionais; um alerta não confirma fraude. Os limiares iniciais servem ao laboratório e precisam ser ajustados com uma baseline real.

## Arquitetura e isolamento

- O Zabbix Server, a interface Web e seu MySQL ficam em `observability_net`.
- O MySQL do Zabbix usa o volume `zabbix_db_data`. Ele é separado do PostgreSQL que contém contas/transações.
- O Agent 2 participa de `bank_net` e `observability_net`: precisa chamar healthchecks internos e consultar Loki.
- O Agent 2 **não** monta `/var/run/docker.sock`. Ele consulta endpoints HTTP/TCP permitidos no script e envia queries de contagem para Loki; não coleta linhas brutas diretamente do daemon Docker.
- O `postgres-exporter` participa de `data_net` e `observability_net` para consultar estatísticas do PostgreSQL e expor métricas ao Prometheus. Usa somente a role `prometheus_exporter` e `pg_monitor`, não a conta `bank_app`.
- Só a interface Web do Zabbix publica porta no host, vinculada a `127.0.0.1:8082`. Server, agent, MySQL e exporter não têm porta publicada no host.

A configuração continua sendo de laboratório local: o banco do Zabbix não tem alta disponibilidade e o tráfego interno entre containers não usa TLS por padrão. A stack não encaminha notificações para e-mail, SMS, Slack ou outro serviço externo.

## Comandos úteis

Execute os comandos a partir de `infra/`, exceto quando indicado:

```bash
# Conferir serviços
docker compose ps
docker compose logs --tail=100 zabbix-db zabbix-db-init zabbix-server zabbix-web zabbix-agent2 zabbix-bootstrap

# Inspecionar itens de métrica e saúde PostgreSQL
curl -s http://127.0.0.1:9090/api/v1/targets
curl -s --get --data-urlencode 'query=pg_up' http://127.0.0.1:9090/api/v1/query

# Reexecutar o bootstrap idempotente (por exemplo, depois de ajuste na lista de checks)
docker compose run --rm zabbix-bootstrap
```

Se o bootstrap falhar, consulte seu log antes de reiniciá-lo. O bootstrap troca a senha padrão somente quando consegue autenticar com `Admin/zabbix`; se a senha de um banco Zabbix já inicializado tiver sido alterada manualmente ou se `ZABBIX_ADMIN_PASSWORD` for trocada sem atualizar o usuário correspondente, a autenticação deve ser reconciliada manualmente antes de reexecutar o bootstrap.

## PostgreSQL já inicializado

Em um volume novo, `db/init/005_monitoring_role.sql` cria a role do exporter automaticamente durante o bootstrap do PostgreSQL.

Em um volume existente, os scripts de `docker-entrypoint-initdb.d` não são reaplicados. Faça backup, configure `DB_EXPORTER_PASSWORD` em `infra/.env`, mantenha o serviço `db` em execução e aplique a migração pela raiz do repositório:

```bash
cd infra
docker compose up -d db
cd ..
bash scripts/migrate-db.sh
cd infra
docker compose up -d --build
```

Depois, valide `http://localhost:9090/targets` e confirme que a query `pg_up` retorna `1`. Nunca use `docker compose down -v` como etapa de migração: esse comando apaga os volumes e os dados persistidos.

## Limites conhecidos

Esta integração oferece disponibilidade básica e alertas sobre sinais de log; não é um SIEM, não realiza correlação avançada de eventos, não substitui auditoria de banco e não garante detecção de todos os incidentes. O Zabbix está integrado no Compose; os manifests em `k8s/` ainda não incluem seus componentes. Validação real, tuning de retenção, notificações externas e implantação em Kubernetes precisam de trabalho e testes próprios.

Referências oficiais: [documentação de containers do Zabbix 7.4](https://www.zabbix.com/documentation/7.4/pt/manual/installation/containers), [postgres_exporter](https://github.com/prometheus-community/postgres_exporter).
