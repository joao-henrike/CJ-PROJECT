# Roteiro de defesa — Banco Aurora

**Duração sugerida:** 8–10 minutos. Ajuste ao tempo definido pela banca.  
**Mensagem principal:** o projeto demonstra uma arquitetura bancária fictícia local, com segmentação, observabilidade e testes reproduzíveis; não deve ser confundido com um banco real ou ambiente de alta disponibilidade entre máquinas.

## 1. Abertura (45 s)

"Este projeto simula a infraestrutura técnica de um banco fictício. Meu objetivo foi separar a interface, as APIs e os dados, limitar a superfície de entrada, centralizar métricas e logs e demonstrar como perceber e recuperar falhas. Tudo roda localmente em Docker Compose; a nuvem não faz parte desta fase."

## 2. Arquitetura (1 min)

Mostrar o [diagrama de arquitetura](architecture.md) e explicar o fluxo navegador → edge-lb → firewall → gateway → frontend/APIs. Destacar que as APIs autorizadas usam `data_net` para alcançar PostgreSQL, enquanto `client_net` e `data_net` são redes internas. Mencionar que réplicas estão no mesmo host: elas ajudam a recuperar falhas de processo, mas não uma falha do PC.

## 3. Demonstração funcional (1 min)

Abrir a aplicação em `http://127.0.0.1:8080` e executar cadastro/login, consulta de saldo e uma transferência sintética. Não usar credenciais nem dados pessoais reais. Explicar a autorização baseada em sessão/JWT e os controles de idempotência/transação descritos no README.

## 4. Hardening (1 min)

Mostrar `apps/firewall/nginx.conf` e `infra/docker-compose.yml`: portas locais, métodos permitidos, limites de taxa/corpo, redes internas, limites de recursos e rotação de logs. Reconhecer que limite por IP não é distribuído entre réplicas e que o acesso ao Docker socket é privilegiado.

## 5. Observabilidade (1 min 30 s)

Mostrar o dashboard operacional e o dashboard de governança. Percorrer as cinco visões pelos títulos dos painéis: executiva, infraestrutura/desempenho, segurança/incidentes, vulnerabilidades/riscos e governança/conformidade. Mostrar Prometheus targets, Grafana e logs Loki. Explicar que findings npm/Trivy são artefatos revisados por humanos, e que não há notificações externas configuradas.

## 6. Incidente e recuperação (1 min 30 s)

Executar a evidência medida mais recente:
```bash
bash scripts/test-incident-replica-failure.sh
```
Este comando para somente uma réplica de `accounts-api`, espera a série desaparecer do DNS-SD, verifica o alerta de capacidade degradada, inicia a réplica de novo e exige que a API volte. Apresentar os valores **reais** de `MTTD` e `MTTR` emitidos pelo terminal/CI; nunca inventá-los. Se não houver run verde, descrever a execução como pendente.

## 7. Backup e escala (1 min)

Mostrar os comandos:
```bash
bash scripts/backup-db.sh
bash scripts/test-backup-restore.sh
```
Explicar que o restore de teste usa banco temporário e não sobrescreve a base original. Mostrar a execução de `scripts/test-autoscaling.sh` pela CI; o override usa limiares curtos e não substitui a política normal.

## 8. Limitações e próximos passos (1 min)

Ser transparente sobre: PostgreSQL sem failover, host único, sockets Docker, rate limit por instância, ausência de envio de alertas externos, scanners ainda não bloqueantes e baseline de tráfego que exige dados representativos. Não afirmar conformidade certificada, pentest completo ou prevenção de fraude real.

## Perguntas esperadas

**É um banco real?** Não. O nome Banco Aurora é fictício; a aplicação não está conectada a pagamentos reais ou SPI/DICT.

**Réplicas significam alta disponibilidade?** Não entre hosts. Elas ajudam na recuperação de uma instância enquanto o PC/daemon e o banco continuam disponíveis.

**Como sabe que o alerta funciona?** Pelo `promtool` com série sintética e pelo incidente de réplica que injeta falha, observa o alert firing e mede os tempos. Os resultados são apresentados somente depois da execução verde.

**O dashboard comprova conformidade?** Não. Ele organiza indicadores e evidências, mas certificação exige escopo, revisão, controles formais e avaliação independente.

**Por que não enviar alertas para Slack/e-mail?** Não há credenciais nem canal de notificação definido; o Alertmanager fica no laboratório local. Um canal externo só deve ser configurado com requisito e segredo gerenciado.

**Qual é o risco residual mais importante?** Host único e acesso privilegiado ao Docker socket, seguidos por ausência de failover do PostgreSQL e notificação externa.
