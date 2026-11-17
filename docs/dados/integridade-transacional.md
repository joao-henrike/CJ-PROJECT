# CJ-PROJECT — contrato de transações, identidade e integridade

> **Status:** descrição da implementação declarada na `main` de 16/11/2026, baseada nos serviços Python e no esquema MariaDB. **Não constitui homologação de operações reais** e não prova comportamento concorrente no computador do operador. Os dados, saldos, cartões e Pix são **fictícios**.

## 1. Responsabilidades e fronteiras

```text
Navegador / App (JWT, Idempotency-Key, TOTP opcional)
    → HTTPS TLS-edge → firewall Nginx → gateway Nginx
    → Auth Service  ────────────→ MariaDB (usuários/sessões)
    → Accounts API  ────────────→ MariaDB (contas, saldo, ledger, Pix, agendamentos)
    → Payments Service → Accounts API → MariaDB (sem ledger no Payments)
```

- [`auth-service`](../../apps/backend/auth-service/README.md) emite JWT com identificação de titular e controla sessão.
- [`accounts-api`](../../apps/backend/accounts-api/README.md) associa a **conta de origem ao titular autenticado**, não a um identificador de conta informado livremente no corpo pelo cliente; essa é a barreira principal contra IDOR em transferências.
- [`payments-service`](../../apps/backend/payments-service/README.md) encaminha Authorization, `Idempotency-Key` e, quando presente, `X-Transaction-TOTP` pelo cliente `httpx`; **não** calcula e grava ledger próprio.
- [MariaDB 11.4](../../db/mariadb/README.md) mantém `accounts.balance_cents`, `blocked_balance_cents` e `transactions`, além de chaves Pix, cartões, sessão e auditoria.

## 2. Fluxo de transferência — implementação

Fonte de código: [`accounts_api/services.py`](../../apps/backend/accounts-api/accounts_api/services.py), [`repositories.py`](../../apps/backend/accounts-api/accounts_api/repositories.py), [`routes.py`](../../apps/backend/accounts-api/accounts_api/routes.py).

1. O handler **POST `/api/accounts/transfers`** recebe JSON e a chave `Idempotency-Key`, parseia `TransferCommand` e deriva o titular do contexto JWT autenticado.
2. Accounts API resolve conta de origem pela identidade autenticada e destino pelo identificador bancário/chave Pix; origem e destino iguais são rejeitados.
3. Dentro de **`repo.transaction()`**, trava as duas linhas de conta com `SELECT ... FOR UPDATE` em **ordem determinística de IDs**, para diminuir risco de deadlock em transferências cruzadas.
4. Se existe transação anterior com a **mesma chave e mesma conta de origem**, compara destino, valor e `biller_name`; chave reutilizada para payload diferente retorna **HTTP 409**.
5. Se a transação anterior foi recusada por saldo, o replay com a mesma chave retorna **HTTP 422**; se foi aceita, reutiliza o **mesmo comprovante/ID**, sem novo débito.
6. Confere status `active` das contas e calcula saldo disponível: `balance_cents - blocked_balance_cents`.
7. Se o saldo for insuficiente, grava **evento de transação `failed`** na tabela (sem débito/crédito), confirma o registro e retorna **HTTP 422**.
8. Se aprovado, executa débito e crédito em `accounts` e grava uma linha `transactions` com `status='success'` **na mesma transação SQL**; somente depois do commit retorna o comprovante **HTTP 201**.
9. Métricas de resultado e evento JSON são registrados após o processamento; não equivalem a recibo/ledger persistido por si sós.

O esquema [`001_schema.sql`](../../db/mariadb/001_schema.sql) define `UNIQUE KEY uq_transactions_source_idempotency (source_account_id, idempotency_key)`, FKs de origem e destino para `accounts.id` e restrição `amount_cents > 0`. **Chave de idempotência é opcional na interface**; sem ela, o fluxo não tem a proteção de replay pela mesma chave. O cliente deve enviar chave estável por operação e preservá-la em retries.

## 3. Fluxos especializados

| Recurso | Código / dados | Particularidades |
| --- | --- | --- |
| Pix fictício | [`pix.py`](../../apps/backend/accounts-api/accounts_api/pix.py), `pix_keys` | Resolve identificador, reaproveita serviço de transferência; **sem SPI/DICT** |
| Pagamento fictício | [`payments_service/accounts_client.py`](../../apps/backend/payments-service/payments_service/accounts_client.py), Accounts | `payments-service` delega o lançamento ao serviço dono do ledger; timeouts exigem retry com mesma chave |
| Cartão virtual / NFC de demonstração | [`cards.py`](../../apps/backend/accounts-api/accounts_api/cards.py), `payment_cards` | Cartão virtual local, autorização via API; **não é EMV nem rede de adquirência real** |
| MFA por titular | [`banking_extras.py`](../../apps/backend/accounts-api/accounts_api/banking_extras.py), `account_security_settings` | TOTP opcional com replay guardado em `last_totp_step`; a sessão/autorização permanecem obrigatórias |
| Agendamentos | `scheduled_transfers`, worker em `banking_extras.py` | Reserva `blocked_balance_cents`; worker usa `FOR UPDATE SKIP LOCKED` e grava resultado; múltiplas réplicas precisam de validação concorrente |
| Administração | [`admin.py`](../../apps/backend/accounts-api/accounts_api/admin.py) | Roles e step-up auditáveis; não transferir autoridade para o frontend |

## 4. Erros que NÃO devem ser tratados como êxito

| HTTP / condição | Significado operacional |
| --- | --- |
| `201` após transferência | API afirma que a transação foi criada, **mas auditoria precisa confirmar ledger e saldos** |
| `422` saldo insuficiente | Rejeição de negócio; pode deixar uma linha de falha no ledger |
| `409` mesma chave, dados diferentes | Violação de contrato de idempotência; **não tentar nova chave automaticamente** |
| `401` / `403` | Sessão inválida/autorizações; não são falhas necessariamente do banco |
| `428` | MFA exigido em fluxo que o habilitou |
| `500` / `502` | Falha de serviço ou upstream; status indeterminado no cliente exige **consultar o recibo/ledger antes de novo envio** |
| `up=1` Prometheus | Apenas scrape do serviço, **não** prova crédito/débito persistido |

## 5. Provas exigidas em testes de aceitação

**Somente em stack completa separada e com dados sintéticos:**

1. Registrar IDs fictícios de origem/destino, saldos antes, reserva e um `Idempotency-Key` único; excluir tokens e dados sensíveis do relatório.
2. Transferir valor válido e exigir `201`; conferir saldo origem `-valor`, saldo destino `+valor`, transação `success`, comprovante acessível somente ao titular autorizado.
3. Repetir o request **com a mesma chave e mesmo payload**: mesmo ID, nenhuma movimentação adicional.
4. Reutilizar a chave com valor/destino diferente: deve retornar `409`, sem novo débito.
5. Forçar saldo insuficiente em conta fictícia: `422`, sem débito, com evento de falha audível e chave associada.
6. Testar duas transferências concorrentes, ordem inversa das contas, timeout seguido de replay e reservas por agendamento — **somente na base de teste**, com expectativa de atomicidade e nenhuma duplicata.
7. Conferir as séries e logs de Auth/Accounts/Payments no Prometheus e Loki; não depender do `load-generator` como única evidência de entrega.

**Não execute `scripts/smoke-test.sh` na stack persistente**: o script usa saldo do cliente seed `cliente1` e não realiza cleanup. `scripts/validate-e2e.sh` também escreve em banco e usa o Compose base por padrão; leia o aviso no [runbook ponta a ponta](../runbooks/VALIDACAO_PONTA_A_PONTA.md).

## 6. Limitações e próximos passos

- Não há transação bancária real, liquidação entre instituições ou proteção ponta a ponta entre usuários. O servidor precisa interpretar valores/identificadores para autorizar e registrar o ledger.
- São necessários testes de concorrência, falha de rede após commit, permanência de `Idempotency-Key` e worker agendado; um status HTTP isolado não os substitui.
- Para validação SQL **somente leitura**, consulte [runbook de reconciliação](../runbooks/RECONCILIACAO_TRANSACOES.md). Para mudanças de esquema e backups, consulte [MariaDB](../../db/mariadb/README.md) e [backup](../runbooks/BACKUP_RESTAURACAO.md).
- A proposta de criptografia pós-quântica é **futura e não implantada**: [estado criptográfico e decisão PQC](../CRIPTOGRAFIA_ATUAL_E_PQC.md).
