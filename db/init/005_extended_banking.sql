-- Extended banking capabilities. This is a demonstration ledger, not a payment rail.
ALTER TABLE customers
    ADD COLUMN IF NOT EXISTS contact_email VARCHAR(160),
    ADD COLUMN IF NOT EXISTS phone_e164 VARCHAR(16),
    ADD COLUMN IF NOT EXISTS phone_verified BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE accounts
    ADD COLUMN IF NOT EXISTS blocked_balance_cents BIGINT NOT NULL DEFAULT 0;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'accounts_blocked_balance_nonnegative') THEN
        ALTER TABLE accounts ADD CONSTRAINT accounts_blocked_balance_nonnegative
            CHECK (blocked_balance_cents >= 0 AND blocked_balance_cents <= balance_cents);
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS account_preferences (
    customer_id INTEGER PRIMARY KEY REFERENCES customers(id) ON DELETE CASCADE,
    email_notifications BOOLEAN NOT NULL DEFAULT TRUE,
    sms_notifications BOOLEAN NOT NULL DEFAULT FALSE,
    login_alerts BOOLEAN NOT NULL DEFAULT TRUE,
    transfer_alerts BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS account_security_settings (
    customer_id INTEGER PRIMARY KEY REFERENCES customers(id) ON DELETE CASCADE,
    transaction_mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    totp_secret_encrypted TEXT,
    last_totp_step BIGINT NOT NULL DEFAULT -1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT account_security_mfa_secret_consistent CHECK (
        (transaction_mfa_enabled = FALSE) OR totp_secret_encrypted IS NOT NULL
    )
);
ALTER TABLE account_security_settings ADD COLUMN IF NOT EXISTS last_totp_step BIGINT NOT NULL DEFAULT -1;

CREATE TABLE IF NOT EXISTS auth_sessions (
    session_id VARCHAR(64) PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    username VARCHAR(160),
    device_label VARCHAR(200) NOT NULL DEFAULT 'Navegador desconhecido',
    user_agent TEXT,
    ip_address VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_auth_sessions_customer_active
    ON auth_sessions(customer_id, created_at DESC) WHERE revoked_at IS NULL;

CREATE TABLE IF NOT EXISTS auth_access_events (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    username VARCHAR(160),
    event_type VARCHAR(40) NOT NULL,
    success BOOLEAN NOT NULL,
    ip_address VARCHAR(64),
    user_agent TEXT,
    session_id VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_auth_access_events_customer
    ON auth_access_events(customer_id, created_at DESC);
ALTER TABLE auth_sessions ALTER COLUMN username TYPE VARCHAR(160);
ALTER TABLE auth_access_events ALTER COLUMN username TYPE VARCHAR(160);
CREATE INDEX IF NOT EXISTS idx_auth_access_events_username
    ON auth_access_events(username, created_at DESC);

CREATE TABLE IF NOT EXISTS phone_verification_challenges (
    id BIGSERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    phone_e164 VARCHAR(16) NOT NULL,
    code_hmac VARCHAR(64) NOT NULL,
    failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE phone_verification_challenges ADD COLUMN IF NOT EXISTS failed_attempts INTEGER NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS idx_phone_challenges_customer
    ON phone_verification_challenges(customer_id, created_at DESC);

CREATE TABLE IF NOT EXISTS scheduled_transfers (
    id BIGSERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    source_account_id INTEGER NOT NULL REFERENCES accounts(id),
    dest_account_id INTEGER NOT NULL REFERENCES accounts(id),
    amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
    scheduled_for TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'scheduled'
        CHECK (status IN ('scheduled', 'executed', 'failed', 'cancelled')),
    idempotency_key VARCHAR(128),
    failure_reason VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    executed_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    CHECK (source_account_id <> dest_account_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_scheduled_transfer_idempotency
    ON scheduled_transfers(source_account_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_scheduled_transfers_due
    ON scheduled_transfers(scheduled_for, id) WHERE status = 'scheduled';

GRANT SELECT, INSERT, UPDATE, DELETE ON account_preferences, account_security_settings,
    auth_sessions, auth_access_events, phone_verification_challenges, scheduled_transfers TO bank_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO bank_app;
