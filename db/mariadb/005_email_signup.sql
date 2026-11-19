-- Cadastro local com prova de posse de email, sem criar a conta antes do OTP.
-- Aplicado automaticamente pelo entrypoint MariaDB APENAS em volume novo.
-- Para bancos persistentes: executar scripts/migrate-email-signup.sh (idempotente).
-- Volumes anteriores podem nao ter as colunas criadas pelo schema atual.
ALTER TABLE customers
  ADD COLUMN IF NOT EXISTS contact_email VARCHAR(160) NULL,
  ADD COLUMN IF NOT EXISTS phone_e164 VARCHAR(16) NULL,
  ADD COLUMN IF NOT EXISTS phone_verified BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users
  ADD COLUMN IF NOT EXISTS email VARCHAR(160) NULL,
  ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT FALSE,
  ADD UNIQUE INDEX IF NOT EXISTS uq_users_email (email);

CREATE TABLE IF NOT EXISTS email_signup_challenges (
  challenge_id VARCHAR(64) NOT NULL PRIMARY KEY,
  full_name VARCHAR(120) NOT NULL,
  username VARCHAR(60) NOT NULL,
  document_id VARCHAR(20) NULL,
  password_hash VARCHAR(200) NOT NULL,
  email VARCHAR(160) NOT NULL,
  phone_e164 VARCHAR(16) NULL,
  code_hmac CHAR(64) NOT NULL,
  failed_attempts INT NOT NULL DEFAULT 0,
  expires_at DATETIME(6) NOT NULL,
  sent_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_email_signup_username (username),
  UNIQUE KEY uq_email_signup_email (email),
  UNIQUE KEY uq_email_signup_document (document_id),
  KEY idx_email_signup_expiration (expires_at),
  CONSTRAINT chk_email_signup_attempts CHECK (failed_attempts BETWEEN 0 AND 5)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
