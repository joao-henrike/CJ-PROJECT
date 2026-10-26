-- Operações financeiras: beneficiário persistido e idempotência por conta de origem.
-- É seguro executar mais de uma vez; volumes existentes podem aplicar este arquivo manualmente.
ALTER TABLE transactions
  ADD COLUMN IF NOT EXISTS biller_name VARCHAR(120),
  ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(100);

CREATE UNIQUE INDEX IF NOT EXISTS uq_transactions_source_idempotency
  ON transactions (source_account_id, idempotency_key)
  WHERE idempotency_key IS NOT NULL;
