# Runbook — reconciliação do ledger fictício, saldos e idempotência (somente leitura)

> **Estado:** procedimento de auditoria *read-only*, derivado de [`001_schema.sql`](../../db/mariadb/001_schema.sql), [`services.py`](../../apps/backend/accounts-api/accounts_api/services.py), [`repositories.py`](../../apps/backend/accounts-api/accounts_api/repositories.py) e [`banking_extras.py`](../../apps/backend/accounts-api/accounts_api/banking_extras.py). **Não realiza transferências nem modifica saldos.** Não comprova sozinho consistência financeira integral; o banco contém saldos iniciais fictícios e registros `failed`, cartões e reservas.

## 1. Pré-requisitos e cautelas

- Conferir `main`, SHA, data/hora, projeto Compose, nome e volume do MariaDB em uso; não manipular banco real nem dados pessoais.
- Confirmar que `infra/.env` é o arquivo da instalação **já iniciada**; jamais gerar segredos novos ao investigar.
- O gerador de carga `load-generator` escreve eventos de demonstração, podendo alterar contagens enquanto o diagnóstico ocorre. Não o desligue sem autorização; se possível use uma janela de teste sem tráfego.
- Se houver suspeita de corrupção/integridade, preserve status, logs e backup antes de alterar a instância. Este runbook executa apenas SQL `SELECT`.

## 2. Definir o comando Compose do modo HTTPS

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1

dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml \
    -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}

git branch --show-current
git rev-parse --short HEAD
dc ps db auth-service accounts-api payments-service
```

## 3. Auditoria SQL agregada, sem nomes de clientes nem segredos

Este bloco utiliza a senha **somente dentro do container**, sem colocá-la em argumentos de comando do host. A transação `READ ONLY` mantém um snapshot consistente durante as consultas; em caso de erro SQL, a CLI deve retornar código diferente de zero.

```bash
dc exec -T db sh -ec '
  MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb \
    --protocol=socket -uroot --database="$MARIADB_DATABASE" \
    --batch --skip-column-names
' <<'SQL'
START TRANSACTION READ ONLY;

SELECT 'accounts_total', COUNT(*) FROM accounts;
SELECT 'transactions_total', COUNT(*) FROM transactions;
SELECT 'success_total', COUNT(*) FROM transactions WHERE status='success';
SELECT 'failed_total', COUNT(*) FROM transactions WHERE status='failed';

-- Saldos negativos e reservas inconsistentes: espera-se 0 para cada caso.
SELECT 'accounts_negative_balance', COUNT(*)
  FROM accounts WHERE balance_cents < 0;
SELECT 'accounts_invalid_blocked_balance', COUNT(*)
  FROM accounts
  WHERE blocked_balance_cents < 0 OR blocked_balance_cents > balance_cents;

-- Valor fora de faixa, par origem/destino igual e referências ausentes.
SELECT 'transactions_nonpositive_amount', COUNT(*)
  FROM transactions WHERE amount_cents <= 0;
SELECT 'transactions_same_source_dest', COUNT(*)
  FROM transactions
  WHERE source_account_id IS NOT NULL
    AND dest_account_id IS NOT NULL
    AND source_account_id = dest_account_id;
SELECT 'transactions_missing_source', COUNT(*)
  FROM transactions t LEFT JOIN accounts a ON a.id=t.source_account_id
  WHERE t.source_account_id IS NOT NULL AND a.id IS NULL;
SELECT 'transactions_missing_destination', COUNT(*)
  FROM transactions t LEFT JOIN accounts a ON a.id=t.dest_account_id
  WHERE t.dest_account_id IS NOT NULL AND a.id IS NULL;

-- Pares (conta, chave) duplicados devem ser impossíveis após UNIQUE.
SELECT 'duplicate_idempotency_pairs', COUNT(*)
FROM (
  SELECT source_account_id, idempotency_key
  FROM transactions
  WHERE source_account_id IS NOT NULL AND idempotency_key IS NOT NULL
  GROUP BY source_account_id, idempotency_key
  HAVING COUNT(*) > 1
) d;

COMMIT;
SQL
```

## 4. Como interpretar sem conclusões falsas

| Resultado | Interpretação | Limite |
| --- | --- | --- |
| `accounts_negative_balance = 0` | Nenhuma conta com saldo abaixo de zero neste snapshot | Não prova saldos corretos em relação ao histórico inicial |
| `accounts_invalid_blocked_balance = 0` | Reserva de saldo dentro dos limites em cada conta | Não prova que o agendador processou cada reserva uma única vez |
| `transactions_nonpositive_amount = 0` | Todas as transações registradas têm valor positivo | Não prova que ausência de transação não ocorreu |
| `transactions_same_source_dest = 0` | Sem mesmo ID origem/destino no registro | Ainda exige validar semântica de pagamentos e contas especiais |
| `transactions_missing_source/destination = 0` | Sem FKs órfãs nos campos não nulos | Linhas com IDs nulos podem ser permitidas pelo schema |
| `duplicate_idempotency_pairs = 0` | Nenhuma repetição de `(source_account_id, idempotency_key)` | **Chave nula não é protegida** contra retries por UNIQUE |
| `failed_total > 0` | Pode refletir tentativas recusadas por saldo insuficiente | Não classificar automaticamente como fraude, corrupção ou indisponibilidade |

Não compare **`SUM(accounts.balance_cents)` diretamente com `SUM(transactions.amount_cents)`**: o schema possui contas de seed, reserva de agendamento, pagamentos e lançamentos `failed`; uma soma simplista gera falsos positivos.

## 5. Correlacionar API, métricas e logs

```bash
curl --noproxy '*' -fsS https://cjbank.com/api/accounts/health
curl --noproxy '*' -fsS https://cjbank.com/api/payments/health
curl --noproxy '*' -fsSG \
  --data-urlencode 'query=bank_transfers_total' \
  http://127.0.0.1:9090/api/v1/query

dc logs --tail=75 accounts-api payments-service
```

Métricas/logs mostram operações observadas, **não são fonte autoritativa do saldo**. A fonte de verdade da transação é a persistência MariaDB confirmada pela Accounts API. Não divulgar identificadores ou tokens; mantenha os resultados agregados.

## 6. Teste de ida e volta — somente ambiente completo isolado

Para confirmar que um usuário envia e outro recebe, é necessário **um teste com escrita** em uma stack **diferente da instalação persistente**: saldos antes/depois, conta origem = titular JWT, mesma `Idempotency-Key` em retry, 409 para dados alterados, 422 sem saldo, ledger/comprovante, transação SQL e ausência de duplicatas.

- `scripts/validate-e2e.sh` **não usa `docker-compose.test.yml` por padrão**: ele utiliza o Compose base e cria/remove registros no banco ativo.
- `scripts/smoke-test.sh` altera o saldo seed de `cliente1` e não faz cleanup automático.
- **Não execute nenhum desses scripts no banco persistente apenas para demonstrar integridade**. Consulte [validação ponta a ponta](VALIDACAO_PONTA_A_PONTA.md) e [contratos transacionais](../TRANSACOES_IDENTIDADE_INTEGRIDADE.md).

## 7. Encerramento e escalonamento

Registre SHA, hora, projeto Compose, contagens agregadas e resultado de cada invariável. Se houver inconsistência: **não corrigir saldo manualmente**, não reexecutar transferências com chave nova, não restaurar backup sobre o volume ativo. Preserve evidências e acione [playbook de recuperação de dados](../playbooks/RECUPERACAO_DADOS.md) e [runbook de backup](BACKUP_RESTAURACAO.md).

**Aceite mínimo desta auditoria:** conectividade SQL, todos os invariantes estruturais zerados e nenhuma diferença não explicada entre observações. **Aceite de negócio** requer ensaio isolado com escrita e validação de idempotência, autorização, concorrência e retorno.
