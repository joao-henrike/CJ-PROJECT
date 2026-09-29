-- Suporte a cadastro de novos clientes (login local ou via Google OAuth).
-- Antes desta migracao, so existiam os 5 clientes fictícios do seed inicial.

-- CPF passa a ser opcional: quem se cadastra via Google nao informa CPF
-- neste MVP (isso seria uma etapa extra de "completar cadastro" numa
-- aplicacao real, sujeita a regra de KYC).
ALTER TABLE customers ALTER COLUMN document_id DROP NOT NULL;

ALTER TABLE users
  ADD COLUMN IF NOT EXISTS email         VARCHAR(160) UNIQUE,
  ADD COLUMN IF NOT EXISTS auth_provider VARCHAR(20) NOT NULL DEFAULT 'local',
  ADD COLUMN IF NOT EXISTS google_sub    VARCHAR(255) UNIQUE;

ALTER TABLE users ALTER COLUMN username      DROP NOT NULL;
ALTER TABLE users ALTER COLUMN password_hash DROP NOT NULL;

ALTER TABLE users DROP CONSTRAINT IF EXISTS chk_auth_provider;
ALTER TABLE users ADD  CONSTRAINT chk_auth_provider
  CHECK (auth_provider IN ('local', 'google'));

-- login local sempre tem username+senha; login Google sempre tem google_sub.
-- Garante no banco o que a aplicacao ja valida, contra bug futuro.
ALTER TABLE users DROP CONSTRAINT IF EXISTS chk_local_credentials;
ALTER TABLE users ADD  CONSTRAINT chk_local_credentials
  CHECK (auth_provider <> 'local' OR (username IS NOT NULL AND password_hash IS NOT NULL));

ALTER TABLE users DROP CONSTRAINT IF EXISTS chk_google_credentials;
ALTER TABLE users ADD  CONSTRAINT chk_google_credentials
  CHECK (auth_provider <> 'google' OR google_sub IS NOT NULL);

-- Gera o proximo numero de conta para novos cadastros. Comeca em 6: os
-- clientes 1-5 do seed ja usam 00001-1 .. 00005-5, e a conta de sistema
-- BILLERS-0 esta fora desse esquema numerico.
CREATE SEQUENCE IF NOT EXISTS account_number_seq START WITH 6;
