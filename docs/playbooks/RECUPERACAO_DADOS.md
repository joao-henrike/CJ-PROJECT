# Playbook — Corrupção ou perda de dados / restauração de backup

> **Gatilho:** observar o sintoma descrito no título. **Impacto potencial:** Crítico se integridade do ledger estiver em dúvida. O CJ-PROJECT é fictício, mas a integridade dos dados do laboratório precisa ser preservada. Não alterar produção ou dados de terceiros; este é um laboratório em Docker Compose.

## 1. Triagem factual e acionamento

Registrar horário, SHA `main`, projeto Compose, serviços atingidos e erro exato, sem expor credenciais. Separar fatos do que ainda é hipótese.

## 2. Hipóteses a testar

- Esquema alterado sem migração e volume já persistido
- Falha de IO/disco/volume Docker
- Dump parcial ou credenciais não compatíveis
- Configuração do Compose apontando para nome de projeto/volume diferente
- Reprocessamento de transação sem idempotência

## 3. Coleta de evidências (somente leitura)

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
git rev-parse --short HEAD
dc ps db zabbix-db
dc logs --tail=150 db zabbix-db
sudo docker volume ls --filter name=cjbank
find backups -maxdepth 1 -type f -name '*.sql' -printf '%f %s bytes\n' 2>/dev/null || true
```

Antes de ações corretivas, preservar logs e registrar se o problema continua reproduzível. Não compartilhar dumps brutos de credenciais, sessões ou transações.

## 4. Contenção proporcional

Congelar mudanças de schema e operações sintéticas de escrita se houver risco à integridade (com autorização), preservar imagens/estado/logs do banco e duplicar/guardar backups existentes; nunca usar `down -v`, `volume rm` ou importação de dump na base ativa por reflexo.

## 5. Recuperação controlada

Escolher backup consistente e verificar SHA/metadata, criar instância **isolada** com projeto, portas e volumes distintos, restaurar ali, validar schemas/tabelas e E2E autorizado. Só planejar migração/cutover após comparação e aprovação; documentar RPO/RTO efetivos, não presumidos.

## 6. Critérios de retorno

Restauração isolada íntegra, testes de dados fictícios e transações idempotentes passando, sem perda não explicada, plano de retorno e observabilidade reabilitada.

## 7. Comunicação e encerramento

Informar impacto, hipótese confirmada/descartada, ação aplicada, resultado de testes, tempo de indisponibilidade e pendências; atualizar runbook e registrar regressão. Em suspeita de comprometimento, seguir [INCIDENTE_SEGURANCA.md](INCIDENTE_SEGURANCA.md) antes de apagar ou sobrescrever evidências.

**Referências:** [runbook backup](../runbooks/BACKUP_RESTAURACAO.md), [MariaDB](../../db/mariadb/README.md), [playbook de transações](TRANSACOES_FALHANDO.md).