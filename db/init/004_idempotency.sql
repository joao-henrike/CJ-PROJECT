-- Idempotência para operações financeiras (transferências e pagamentos).
-- A linha é criada e concluída na mesma transação do ledger; uma requisição
-- concorrente com a mesma chave aguarda a transação original e depois recebe o
-- resultado já persistido, sem executar o débito/crédito novamente.
CREATE TABLE IF NOT EXISTS idempotency_keys (
    id              BIGSERIAL PRIMARY KEY,
    customer_id     INTEGER NOT NULL REFERENCES customers(id),
    scope           VARCHAR(32) NOT NULL,
    key_value       VARCHAR(255) NOT NULL,
    request_hash    CHAR(64) NOT NULL,
    response_status SMALLINT,
    response_body   JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at    TIMESTAMPTZ,
    CONSTRAINT uq_idempotency_customer_scope_key UNIQUE (customer_id, scope, key_value),
    CONSTRAINT chk_idempotency_completion CHECK (
        (response_status IS NULL AND response_body IS NULL AND completed_at IS NULL)
        OR
        (response_status IS NOT NULL AND response_body IS NOT NULL AND completed_at IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_idempotency_created_at ON idempotency_keys(created_at);
