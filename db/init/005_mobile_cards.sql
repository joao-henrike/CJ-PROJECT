-- Virtual demonstration cards for the mobile app.
-- These rows store no real PAN, CVV, magnetic-stripe data or EMV credentials.
CREATE TABLE IF NOT EXISTS payment_cards (
    id          BIGSERIAL PRIMARY KEY,
    account_id  INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    card_type   VARCHAR(16) NOT NULL DEFAULT 'virtual' CHECK (card_type = 'virtual'),
    brand       VARCHAR(20) NOT NULL DEFAULT 'AURORA',
    last_four   CHAR(4) NOT NULL CHECK (last_four ~ '^[0-9]{4}$'),
    status      VARCHAR(16) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'frozen')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at  TIMESTAMPTZ NOT NULL DEFAULT (now() + INTERVAL '4 years')
);

CREATE INDEX IF NOT EXISTS idx_payment_cards_account
    ON payment_cards(account_id, created_at DESC);
