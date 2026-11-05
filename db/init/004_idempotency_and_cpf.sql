-- KISS migration: canonical CPF storage and idempotent transfers/payments.
-- On existing volumes run: bash scripts/migrate-db.sh
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
          FROM customers
         WHERE document_id IS NOT NULL
         GROUP BY regexp_replace(document_id, '[^0-9]', '', 'g')
        HAVING COUNT(*) > 1
    ) THEN
        RAISE EXCEPTION 'CPF duplicado após normalização; resolva os clientes duplicados antes da migração';
    END IF;

    IF EXISTS (
        SELECT 1
          FROM pix_keys
         WHERE key_type = 'cpf'
         GROUP BY regexp_replace(key_value, '[^0-9]', '', 'g')
        HAVING COUNT(*) > 1
    ) THEN
        RAISE EXCEPTION 'Chave Pix CPF duplicada após normalização; resolva as chaves duplicadas antes da migração';
    END IF;
END
$$;

UPDATE customers
   SET document_id = regexp_replace(document_id, '[^0-9]', '', 'g')
 WHERE document_id IS NOT NULL;

UPDATE pix_keys
   SET key_value = regexp_replace(key_value, '[^0-9]', '', 'g')
 WHERE key_type = 'cpf';

CREATE UNIQUE INDEX IF NOT EXISTS uq_customers_document_id_canonical
    ON customers (document_id)
 WHERE document_id IS NOT NULL;

ALTER TABLE transactions
    ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(128),
    ADD COLUMN IF NOT EXISTS biller_name VARCHAR(120);

CREATE UNIQUE INDEX IF NOT EXISTS uq_transactions_source_idempotency
    ON transactions (source_account_id, idempotency_key)
 WHERE idempotency_key IS NOT NULL;

-- Só e-mails explicitamente verificados pelo Google podem ser usados como chave Pix.
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT FALSE;
