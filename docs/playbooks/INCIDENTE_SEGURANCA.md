# Playbook — resposta a incidente de segurança no CJ-PROJECT

> **Tipo:** procedimento defensivo para o **laboratório** CJ Bank, não constitui plano de contingência corporativo aprovado. **Versão documental:** 1.0 (16/11/2026). **Estado:** proposto/operacional a validar, sem incidente real confirmado. Fonte de telemetria: Prometheus, Grafana, Loki/Alloy, Zabbix, firewall Nginx e MariaDB. **Premissa:** nenhuma operação bancária ou dado de cliente real.

## 1. Identificação

- **Cenário:** indícios de acesso indevido, alteração não autorizada de credenciais/roles, falhas de autenticação, exposição de segredo, indisponibilidade ou suspeita de alteração do ledger simulado.
- **Responsável pelo documento:** mantenedor do projeto; validar responsáveis e telefones da organização antes de uso institucional.
- **Data e versão:** 16/11/2026 — v1.0. Registre SHA Git, projeto Compose, host e horário em cada acionamento.
- **Classificação inicial:** evento sob investigação. Não chamar alerta operacional de intrusão comprovada.

## 2. Propósito e escopo

Conter impactos e preservar evidências de ocorrências no CJ-PROJECT: `tls-edge` → `firewall` → `gateway` → APIs, MariaDB, Zabbix, Prometheus/Grafana/Loki/Alloy, secrets locais e código Git. O domínio `cjbank.com` é mapeado somente em `/etc/hosts`; não representa serviço externo. **Não** inclui resposta fora dos sistemas de laboratório ou interação com infraestrutura de terceiros.

## 3. Critérios de ativação

- Alerta `PicoDeAutenticacoesMalsucedidas`, `ServicoIndisponivel`, `TaxaDeErrosHTTPAlta`, uso atípico de CPU ou relatos de conta bloqueada.
- Evidência de `.env`/chaves expostas, alterações Git não aprovadas, papéis `staff_roles` inesperados ou divergência do ledger fictício.
- Indício de indisponibilidade de ferramentas de monitoramento.
- **Limite de interpretação:** o `load-generator` gera logins incorretos (~10% das tentativas) e erros de transferência intencionalmente; **alerta isolado não prova abuso**.

## 4. Ativos e dependências

| Ativo | Dependência | Evidência mínima |
| --- | --- | --- |
| TLS-edge/Firewall/Gateway | Redes `edge_net/client_net/bank_net` | HTTP status, logs Nginx, SHA config |
| Auth Service | MariaDB, JWT_SECRET | health, eventos de login, sessões |
| Accounts/Payments | MariaDB, httpx interno | health, métricas e logs **anonimizados** |
| MariaDB | `mariadb_data`, segredos coerentes | logs, esquema, backup |
| Grafana/Prometheus | `prometheus_data`, datasources | targets, regras, dashboard |
| Loki/Alloy | Docker JSON logs, `loki_data/alloy_data` | streams e timestamps |
| Zabbix | Agent 2, PostgreSQL `zabbix_db_data` | triggers/Latest data |

## 5. Papéis e responsabilidades — RACI

Papéis sugeridos para equipe de laboratório (uma pessoa pode acumular funções se aprovado, mas conflitos de interesse precisam ser tratados):

| Atividade | Incident Commander | SOC/Segurança | Infra/DevOps | Responsável do negócio | Jurídico/Privacidade | Executivo |
| --- | --- | --- | --- | --- | --- | --- |
| Confirmar e classificar incidente | **A** | **R** | C | I | I | I |
| Preservar logs, snapshots e configurações | **A** | **R** | **R** | I | C | I |
| Conter serviço ou revogar sessão/role | **A** | C | **R** | C | C | I |
| Avaliar exposição de dados e obrigações | C | C | I | I | **A/R** | I |
| Autorizar interrupção abrangente/restore | **R** | C | **R** | C | C | **A** |
| Validar recuperação e encerrar | **A** | **R** | **R** | C | C | I |

`R`: executa, `A`: aprova/presta contas, `C`: consultado, `I`: informado. **A matriz é proposta**, não representa responsáveis já designados.

## 6. Escalonamento

1. Operador detecta e registra evidência → SOC/Segurança valida evento, identifica origem das métricas e compara com carga sintética.
2. Incident Commander classifica impacto/urgência, coordena Infra/DevOps e aciona responsáveis de negócio.
3. Se há potencial exposição de dados pessoais, credencial de terceiro ou obrigação regulatória, envolver Jurídico/Privacidade **antes** de divulgação.
4. Decisões de desligar ambiente inteiro, restaurar dados ou mudanças irreversíveis precisam de aprovação executiva quando aplicável.
5. Se não houver equipe formal, registrar quem assumiu cada papel; nunca omitir aprovação.

## 7. Comunicação

Enviar atualização concisa contendo: incidente/ID, horário, sistemas impactados, fatos confirmados, hipóteses, ações já aprovadas, próximos checkpoints e riscos. Omitir CPF, tokens JWT, senhas, backups, códigos MFA e chaves privadas. Comunicações externas somente após avaliação jurídica/gestão, quando aplicável.

## 8. Contenção de curto e longo prazo

- **Curto:** restringir operações de escrita sintéticas se atrapalharem triagem (parar `load-generator` com autorização), limitar exposição de portas e preservar logs. Não eliminar containers/volumes.
- **Contenção direcionada:** identificar serviço/conta específica antes de interromper acesso ou revogar credenciais. Para roles gerenciais, scripts de grant/revoke alteram DB e exigem autorização e backup.
- **Longo:** revisar permissões de secrets, locks, dependências, rate limiting, segregação Docker e rotina de renovação TLS. Evitar alterações simultâneas que destruam capacidade de auditoria.
- Não executar ações invasivas, exploração, ataque de reprodução nem apagar evidências.

## 9. Preservação de evidências antes de ações críticas

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
git rev-parse HEAD
git status -sb
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml ps
# Coleta de janela limitada — revisar conteúdo localmente antes de compartilhar
sudo docker compose --profile https --env-file infra/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml logs --tail=100 \
  firewall gateway auth-service accounts-api payments-service
```

Guardar data/hora, timezone, origem, SHA dos arquivos de evidência e cadeia de custódia conforme política interna. Logs históricos do Loki possuem retenção de `168h`, Prometheus de `15d`; **preserve evidências relevantes antes do vencimento**. Não copiar `.env`, `.local-ca/ca.key` nem dados do banco para chat ou repositório.

## 10. Erradicação

Somente após confirmação da causa: remover configuração/artefato indevido **com método revisado**, atualizar dependência vulnerável, corrigir identidade/role, aplicar patch e rotacionar credenciais pela origem persistida (DB/Zabbix/Grafana/etc.). A troca de `JWT_SECRET` pode invalidar sessões e afetar MFA; deve ter plano de recuperação. Reinstalar a stack cegamente não comprova erradicação.

## 11. Recuperação

1. Testar reparo e regressão em ambiente isolado; especialmente schema e transações fictícias.
2. Restaurar somente serviços afetados com base + overlays HTTPS/security, preservando volumes.
3. Verificar DNS local, TLS sem `-k`, landing e healths, Zabbix, Prometheus, Grafana e Loki.
4. Se DB comprometido/corrompido, seguir [backup/restauração](../runbooks/BACKUP_RESTAURACAO.md) e [recuperação de dados](RECUPERACAO_DADOS.md); não importar dump por cima do original sem plano aprovado.
5. Retorno operacional condicionado a evidências de integridade e autorização dos responsáveis.

## 12. Encerramento e pós-incidente

Concluir com linha do tempo, evidências, fatos confirmados/hipóteses descartadas, causa raiz, ações, custo/impacto operacional (não estimar sem dados), revisão RACI e comunicações, testes de recuperação, riscos residuais, responsáveis e prazos para melhorias. Atualizar [runbooks](../runbooks/README.md), [playbooks](README.md) e documentação do componente.

**Referências:** [segurança](../../security/README.md), [mapa de componentes](../MAPA_COMPONENTES_CONFIGURACOES_MAIN.md), [Prometheus](../../monitoring/prometheus/README.md), [MITRE](../../monitoring/mitre/README.md).
