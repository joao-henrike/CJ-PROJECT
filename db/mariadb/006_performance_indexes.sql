-- Additive candidate indexes; fresh installs get them from 001_schema.sql.
-- Existing volumes: apply explicitly in a maintenance window after backup/EXPLAIN.
CREATE INDEX IF NOT EXISTS idx_transactions_source_kind_created
    ON transactions (source_account_id, kind, created_at);
CREATE INDEX IF NOT EXISTS idx_transactions_dest_kind_created
    ON transactions (dest_account_id, kind, created_at);
CREATE INDEX IF NOT EXISTS idx_scheduled_customer_time
    ON scheduled_transfers (customer_id, scheduled_for, id);
