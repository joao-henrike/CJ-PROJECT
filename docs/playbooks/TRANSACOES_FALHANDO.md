# Playbook — Transferências, Pix ou pagamentos fictícios falhando

> **Gatilho:** Erros HTTP 4xx/5xx em operações simuladas, saldo inesperado ou alertas de taxa de falhas. **Severidade inicial sugerida:** Alta se há risco de estado inconsistente no ledger; média para rejeições esperadas de validação. Ajuste conforme impacto real; não presumir causa só pelo sintoma. **Ambiente:** laboratório da `main` com HTTPS/Compose e operações fictícias.

## 1. Triagem e impacto

- Confirmar momento de início, SHA Git, serviços afetados, alcance (web, API, DB, monitoramento) e quem observou o problema.
- Separar **fatos**, **hipóteses** e **ação proposta**. Registrar resposta HTTP e erros concretos sem segredos.
- Não usar `docker compose down -v`, recriar banco ou regenerar senhas enquanto causa não estiver confirmada.

## 2. Hipóteses que precisam de teste

1. 422 esperado por saldo insuficiente, dados inválidos ou MFA
2. JWT expirado/sessão revogada, 401/403
3. Timeout de payments-service para accounts-api
4. Concorrência/idempotência de transferências ou worker agendado
5. Gerador de carga produz falhas intencionais

## 3. Coleta de evidências — somente leitura

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps accounts-api payments-service db auth-service load-generator
dc logs --tail=110 accounts-api payments-service auth-service
dc logs --tail=60 load-generator
curl --noproxy '*' -fsS https://cjbank.com/api/accounts/health
curl --noproxy '*' -fsS https://cjbank.com/api/payments/health
curl --noproxy '*' -fsSG --data-urlencode 'query=bank_transfers_total' \
 http://127.0.0.1:9090/api/v1/query
```

Guarde logs/observações com data, commit e contexto mínimo; o resultado do comando pode conter informação interna. **Não envie tokens, CPF, senha ou dump de transações.**

## 4. Contenção e decisões

- Registrar horário, status HTTP, Idempotency-Key **sem o token/segredo**, conta fictícia e fluxo afetado.
- Distinguir falha legítima (422) de 500, 502 e inconsistência; não repetir transação com nova chave de idempotência automaticamente.
- Se o gerador gera incidentes artificiais e atrapalha triagem, parar **somente** `load-generator` com autorização e registrar mudança.
- Evitar modificar saldo diretamente no SQL como 'correção' sem plano de reconciliação.

## 5. Recuperação proporcional à causa

Corrigir a causa (credencial, dependência, validação, serviço ou controle de concorrência), executar testes em banco isolado e liberar reprocessamentos somente com mesma chave e garantia de idempotência verificada.

## 6. Validação de retorno

Saúde das duas APIs, resposta HTTP esperada por caso de teste, livro transacional consistente, nenhuma duplicata, alertas regressando a níveis de baseline.

## 7. Encerramento e pós-incidente

Registrar impacto observado, causa demonstrada versus hipótese não confirmada, comando de correção, versões, status de serviços, teste de regressão, falhas residuais, rollback disponível e melhoria preventiva. Se relacionado a acesso indevido ou dado sensível, abrir [playbook de incidente de segurança](INCIDENTE_SEGURANCA.md) e preservar evidências antes de mudanças.

**Referências:** [accounts-api](../../apps/backend/accounts-api/README.md), [payments-service](../../apps/backend/payments-service/README.md), [MariaDB](../../db/mariadb/README.md).