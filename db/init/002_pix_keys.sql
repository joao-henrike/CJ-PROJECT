-- Chaves Pix (fictícias) — permitem identificar uma conta por CPF, e-mail
-- ou chave aleatória, além do número da conta. Migração separada da 001
-- para deixar explícito que é um incremento sobre o schema inicial.

CREATE TABLE IF NOT EXISTS pix_keys (
    id          SERIAL PRIMARY KEY,
    account_id  INTEGER NOT NULL REFERENCES accounts(id),
    key_type    VARCHAR(20) NOT NULL,   -- 'cpf' | 'email' | 'random'
    key_value   VARCHAR(120) NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_pix_keys_value ON pix_keys(key_value);

-- Seed fictício: CPF (reaproveita o document_id já cadastrado) + e-mail para
-- cada cliente de teste.
INSERT INTO pix_keys (account_id, key_type, key_value) VALUES
    (1, 'cpf',   '000.000.001-01'), (1, 'email', 'cliente1@aurora.test'),
    (2, 'cpf',   '000.000.002-02'), (2, 'email', 'cliente2@aurora.test'),
    (3, 'cpf',   '000.000.003-03'), (3, 'email', 'cliente3@aurora.test'),
    (4, 'cpf',   '000.000.004-04'), (4, 'email', 'cliente4@aurora.test'),
    (5, 'cpf',   '000.000.005-05'), (5, 'email', 'cliente5@aurora.test')
ON CONFLICT DO NOTHING;
