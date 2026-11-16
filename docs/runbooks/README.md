# Runbooks — procedimentos operacionais do CJ-PROJECT

> **Branch de referência:** `main`. **Contexto:** laboratório Docker Compose no Kali/Debian com `infra/.env`, volumes persistentes e URL local `https://cjbank.com`. Os comandos são executados dentro do clone Git. **Nunca operar dados reais ou usar comandos de destruição não autorizados.**

## Quando usar

**Runbook** = rotina previsível, passo a passo e com critério de aceite. Para uma **falha/incidente**, use [playbooks](../playbooks/README.md), que incluem investigação, contenção, critérios de retorno e documentação da evidência.

| Runbook | Objetivo | Operação que modifica estado? |
| --- | --- | --- |
| [Operação diária](OPERACAO_DIARIA.md) | Status, health, TLS, logs e telemetria | Pode iniciar stack se desligada |
| [Deploy e atualização](DEPLOY_ATUALIZACAO.md) | Pull main, rebuild seletivo, aprovação e rollback | Sim (imagens/containers) |
| [Rede e HTTPS](REDE_HTTPS.md) | CA local, DNS, firewall, gateway, certificados e testes | Scripts podem alterar hosts/CA |
| [Observabilidade](OBSERVABILIDADE.md) | Prometheus, Grafana, Loki/Alloy, Zabbix, Alertmanager/MITRE | Principalmente leitura |
| [Backup e restauração](BACKUP_RESTAURACAO.md) | Dumps separados MariaDB/PostgreSQL e ensaio de restauração isolada | Cria arquivos; restore só em ambiente de teste |
| [Zabbix e provisionamento](ZABBIX_PROVISIONAMENTO.md) | Bootstrap, Agent 2, templates, datasource Grafana | Diagnóstico; mudanças controladas |
| [Acessos e segredos](ACESSOS_E_SEGREDOS.md) | `.env`, JWT/MFA, roles gerenciais e rotação | Scripts de grant/revoke exigem aprovação |
| [Mobile e NFC](MOBILE_NFC.md) | Expo, Android/iOS, API HTTPS e NFC demonstrativo | Build/device autorizado |
| [Validação e testes](VALIDACAO_TESTES.md) | Matriz PASS/FAIL/WARN/SKIP, E2E isolado | Alguns testes escrevem dados fictícios |
| [Validação ponta a ponta](VALIDACAO_PONTA_A_PONTA.md) | HTTPS → APIs → MariaDB → métricas/logs e integridade transacional | Somente leituras no modo principal; transações apenas no ambiente de teste isolado |
| [Reconciliação do ledger](RECONCILIACAO_TRANSACOES.md) | Saldos, reservas, transações, FKs e idempotência via SQL agregado | Apenas `SELECT`; não realiza pagamentos nem transferências |
| [Manutenção de versões](MANUTENCAO_VERSOES.md) | Tags Docker, npm/Python locks, CI e documentação | Alterações controladas |

## Convenção obrigatória

1. **Preparar:** conferir branch, commit, `git status -sb`, ambiente Docker, backups quando necessário.
2. **Executar:** usar o mesmo projeto e os mesmos três arquivos Compose (base + HTTPS + security), sem misturar modo HTTP base.
3. **Validar:** status do serviço **e** resposta funcional/telemetria; `Running` não é sinônimo de `funcionando`.
4. **Registrar:** data, SHA, operador, resultado esperado/observado, PASS/FAIL/WARN/SKIP e ações tomadas, sem segredos.
5. **Escalonar:** se algum passo falhar ou envolver segurança/dados persistentes, interromper automações de escrita e usar o playbook específico.

## Regras de segurança

Não usar `docker compose down -v`, `docker system prune --volumes`, `git reset --hard`, regeneração de senha em banco inicializado, `curl -k` ou exposição indiscriminada de portas. A CA e o domínio `cjbank.com` são **exclusivamente locais**.

**Referências:** [infra](../../infra/README.md), [apps](../../apps/README.md), [logging](../../logging/README.md), [monitoring](../../monitoring/README.md), [documentação principal](../README.md).
