# Playbooks — diagnóstico e resposta a falhas/incidentes do CJ-PROJECT

> **Branch:** `main`. **Ambiente:** Kali/Debian com Compose base + HTTPS + security; dados e operações **fictícios**. **Protocolo:** coletar evidências → classificar fatos/hipóteses → conter sem destruir dados → corrigir causa confirmada → validar → registrar conclusão. Para rotinas planejadas veja [runbooks](../runbooks/README.md).

## Índice por sintoma

| Sintoma/gatilho | Playbook | Escopo |
| --- | --- | --- |
| Web/TLS/502/503 fora do ar | [WEB_INDISPONIVEL.md](WEB_INDISPONIVEL.md) | DNS local, TLS, firewall, gateway, frontend/APIs |
| `/` retorna HTTP 500 | [FRONTEND_HTTP500.md](FRONTEND_HTTP500.md) | Express, permissões `index.html`, rebuild frontend |
| MariaDB unhealthy ou Access denied | [MARIADB_INDISPONIVEL.md](MARIADB_INDISPONIVEL.md) | Banco, credenciais persistidas, esquema, rede |
| Transferências, Pix, pagamentos falham | [TRANSACOES_FALHANDO.md](TRANSACOES_FALHANDO.md) | Ledger fictício, 422, idempotência, worker |
| Login/JWT/OAuth/MFA falhando | [AUTENTICACAO_FALHANDO.md](AUTENTICACAO_FALHANDO.md) | Auth, sessões, segredos e dependências |
| Grafana vazio ou datasource não responde | [GRAFANA_SEM_DADOS.md](GRAFANA_SEM_DADOS.md) | Prometheus/Loki/Zabbix/dashboards v2 |
| Logs não chegam ao Grafana | [LOGS_INDISPONIVEIS.md](LOGS_INDISPONIVEIS.md) | Docker json-file → Alloy → Loki |
| Alerta/disparo/entrega anormal | [ALERTA_PROMETHEUS.md](ALERTA_PROMETHEUS.md) | Regras, Alertmanager e MITRE opcional |
| Bootstrap Zabbix trava | [ZABBIX_BOOTSTRAP.md](ZABBIX_BOOTSTRAP.md) | PostgreSQL Zabbix, host.update, grafana_reader |
| Mobile HTTPS ou NFC não funciona | [MOBILE_HTTPS_NFC.md](MOBILE_HTTPS_NFC.md) | Expo, CA no telefone, development build |
| Suspeita de perda/corrupção de dados | [RECUPERACAO_DADOS.md](RECUPERACAO_DADOS.md) | Backup, integridade, restore isolado |
| Possível incidente de segurança | [INCIDENTE_SEGURANCA.md](INCIDENTE_SEGURANCA.md) | Contenção defensiva, RACI e evidências, 12 seções |

## Critérios antes de qualquer mudança

1. Registrar commit e hora exatos, serviço e observação concreta; não inferir ataque a partir de CPU ou falha de login.
2. Verificar se o sintoma é gerado pelo `load-generator` (logins e operações fictícias com falhas esperadas).
3. Salvar logs e status necessários **antes** de restart/redeploy; considerar retenção Loki 168h/Prometheus 15d.
4. Confirmar o mesmo `COMPOSE_PROJECT_NAME` e os overlays do ambiente.
5. Nunca apagar volumes, regenerar senhas de bancos existentes, usar `curl -k`, fazer `git reset --hard` ou abrir portas na Internet para tentar consertar.
6. Se houver alteração de ledger/identidade/autorização, exigir aprovação e plano de rollback.
7. Documentar resultado de cada ação como PASS/FAIL/WARN/SKIP e fazer reteste do caminho real do usuário.

## Matriz rápida de escalonamento

- **Somente UI/HTML:** responsável frontend + DevOps.
- **API/banco/ledger:** responsável backend + DBA/Infra, com auditoria de dados.
- **Métricas/logs/alertas:** operador de observabilidade + DevOps.
- **Exposição de credencial/indicador de intrusão:** Segurança/Incident Commander e responsáveis institucionais.
- **Interrupção geral/restore:** aprovação de quem responde pelo ambiente e seus dados.

Esses papéis são **propostos**, não constituem equipe de resposta formalmente designada.

**Links de referência:** [Operação diária](../runbooks/OPERACAO_DIARIA.md), [Arquitetura](../MAPA_COMPONENTES_CONFIGURACOES_MAIN.md), [Módulos](../CATALOGO_MODULOS_APLICACAO_MAIN.md), [componentes](../../apps/README.md), [logs](../../logging/README.md).
