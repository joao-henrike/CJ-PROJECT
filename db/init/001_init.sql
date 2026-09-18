-- Banco Aurora (fictício) — schema inicial do MVP
-- Painel de Governança em Cibersegurança — Projeto Integrador IV (SENAI, 2026.2)
-- Todos os dados abaixo são fictícios/sintéticos, gerados apenas para fins acadêmicos.

CREATE TABLE IF NOT EXISTS customers (
    id           SERIAL PRIMARY KEY,
    full_name    VARCHAR(120) NOT NULL,
    document_id  VARCHAR(20)  NOT NULL UNIQUE,   -- CPF fictício
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    customer_id   INTEGER NOT NULL REFERENCES customers(id),
    username      VARCHAR(60)  NOT NULL UNIQUE,
    password_hash VARCHAR(200) NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS accounts (
    id             SERIAL PRIMARY KEY,
    customer_id    INTEGER REFERENCES customers(id),  -- NULL para conta de sistema (billers)
    account_number VARCHAR(20) NOT NULL UNIQUE,
    balance_cents  BIGINT NOT NULL DEFAULT 0,
    status         VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS transactions (
    id                 SERIAL PRIMARY KEY,
    source_account_id  INTEGER REFERENCES accounts(id),
    dest_account_id    INTEGER REFERENCES accounts(id),
    amount_cents       BIGINT      NOT NULL,
    kind               VARCHAR(20) NOT NULL,   -- 'transfer' | 'payment'
    status             VARCHAR(20) NOT NULL,   -- 'success' | 'failed'
    failure_reason     VARCHAR(100),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_transactions_created_at ON transactions(created_at);
CREATE INDEX IF NOT EXISTS idx_transactions_status     ON transactions(status);
CREATE INDEX IF NOT EXISTS idx_users_username           ON users(username);

-- =========================================================================
-- Seed fictício
-- =========================================================================

INSERT INTO customers (full_name, document_id) VALUES
    ('Cliente Teste Um',    '000.000.001-01'),
    ('Cliente Teste Dois',  '000.000.002-02'),
    ('Cliente Teste Tres',  '000.000.003-03'),
    ('Cliente Teste Quatro','000.000.004-04'),
    ('Cliente Teste Cinco', '000.000.005-05'),
    ('Sistema de Pagamentos (Billers)', '000.000.000-00')
ON CONFLICT DO NOTHING;

-- Senha fictícia para todos os clientes de teste: "teste123"
-- (hash bcrypt real, gerado previamente — ver README.md para instruções de login)
INSERT INTO users (customer_id, username, password_hash) VALUES
    (1, 'cliente1', '$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy'),
    (2, 'cliente2', '$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy'),
    (3, 'cliente3', '$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy'),
    (4, 'cliente4', '$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy'),
    (5, 'cliente5', '$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy')
ON CONFLICT DO NOTHING;

INSERT INTO accounts (customer_id, account_number, balance_cents) VALUES
    (1, '00001-1',    500000),
    (2, '00002-2',    350000),
    (3, '00003-3',   1200000),
    (4, '00004-4',     75000),
    (5, '00005-5',   2000000),
    (6, 'BILLERS-0',        0)   -- conta de sistema: recebe pagamentos de boletos/concessionárias
ON CONFLICT DO NOTHING;
