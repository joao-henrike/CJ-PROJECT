-- CJ Bank MariaDB 11.4 schema.
-- Current MariaDB schema for the CJ Bank transactional application.
-- Keeps the application's banking/API contract while using MariaDB 11.4 as its
-- only transactional data store. Zabbix history is held separately by its own
-- PostgreSQL service; that service never stores the application's bank ledger.

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS customers (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(120) NOT NULL,
  document_id VARCHAR(20) NULL,
  contact_email VARCHAR(160) NULL,
  phone_e164 VARCHAR(16) NULL,
  phone_verified BOOLEAN NOT NULL DEFAULT FALSE,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_customers_document_id (document_id),
  KEY idx_customers_full_name (full_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS users (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  username VARCHAR(60) NULL,
  password_hash VARCHAR(200) NULL,
  auth_provider VARCHAR(20) NOT NULL DEFAULT 'local',
  google_sub VARCHAR(255) NULL,
  email VARCHAR(160) NULL,
  email_verified BOOLEAN NOT NULL DEFAULT FALSE,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_users_username (username),
  UNIQUE KEY uq_users_google_sub (google_sub),
  UNIQUE KEY uq_users_email (email),
  KEY idx_users_customer_id (customer_id),
  CONSTRAINT fk_users_customer FOREIGN KEY (customer_id) REFERENCES customers(id),
  CONSTRAINT chk_auth_provider CHECK (auth_provider IN ('local', 'google')),
  CONSTRAINT chk_local_credentials CHECK (auth_provider <> 'local' OR (username IS NOT NULL AND password_hash IS NOT NULL)),
  CONSTRAINT chk_google_credentials CHECK (auth_provider <> 'google' OR google_sub IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS accounts (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NULL,
  account_number VARCHAR(20) NOT NULL,
  balance_cents BIGINT NOT NULL DEFAULT 0,
  blocked_balance_cents BIGINT NOT NULL DEFAULT 0,
  status VARCHAR(20) NOT NULL DEFAULT 'active',
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_accounts_account_number (account_number),
  KEY idx_accounts_customer_id (customer_id),
  CONSTRAINT fk_accounts_customer FOREIGN KEY (customer_id) REFERENCES customers(id),
  CONSTRAINT chk_accounts_blocked_balance CHECK (blocked_balance_cents >= 0 AND blocked_balance_cents <= balance_cents)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS transactions (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  source_account_id INT UNSIGNED NULL,
  dest_account_id INT UNSIGNED NULL,
  amount_cents BIGINT NOT NULL,
  kind VARCHAR(32) NOT NULL,
  status VARCHAR(20) NOT NULL,
  failure_reason VARCHAR(100) NULL,
  idempotency_key VARCHAR(128) NULL,
  biller_name VARCHAR(120) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_transactions_source_idempotency (source_account_id, idempotency_key),
  KEY idx_transactions_created_at (created_at),
  KEY idx_transactions_status (status),
  KEY idx_transactions_source_created (source_account_id, created_at),
  KEY idx_transactions_dest_created (dest_account_id, created_at),
  KEY idx_transactions_source_kind_created (source_account_id, kind, created_at),
  KEY idx_transactions_dest_kind_created (dest_account_id, kind, created_at),
  CONSTRAINT fk_transactions_source FOREIGN KEY (source_account_id) REFERENCES accounts(id),
  CONSTRAINT fk_transactions_dest FOREIGN KEY (dest_account_id) REFERENCES accounts(id),
  CONSTRAINT chk_transactions_amount CHECK (amount_cents > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS pix_keys (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  account_id INT UNSIGNED NOT NULL,
  key_type VARCHAR(20) NOT NULL,
  key_value VARCHAR(120) NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_pix_keys_key_value (key_value),
  KEY idx_pix_keys_account_type (account_id, key_type),
  CONSTRAINT fk_pix_keys_account FOREIGN KEY (account_id) REFERENCES accounts(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS payment_cards (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  account_id INT UNSIGNED NOT NULL,
  card_type VARCHAR(16) NOT NULL DEFAULT 'virtual',
  brand VARCHAR(20) NOT NULL DEFAULT 'AURORA',
  last_four CHAR(4) NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'active',
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  expires_at DATETIME(6) NOT NULL DEFAULT (CURRENT_TIMESTAMP(6) + INTERVAL 4 YEAR),
  KEY idx_payment_cards_account_created (account_id, created_at),
  CONSTRAINT fk_payment_cards_account FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE,
  CONSTRAINT chk_payment_cards_type CHECK (card_type = 'virtual'),
  CONSTRAINT chk_payment_cards_status CHECK (status IN ('active', 'frozen')),
  CONSTRAINT chk_payment_cards_last_four CHECK (last_four REGEXP '^[0-9]{4}$')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS account_preferences (
  customer_id INT UNSIGNED NOT NULL PRIMARY KEY,
  email_notifications BOOLEAN NOT NULL DEFAULT TRUE,
  sms_notifications BOOLEAN NOT NULL DEFAULT FALSE,
  login_alerts BOOLEAN NOT NULL DEFAULT TRUE,
  transfer_alerts BOOLEAN NOT NULL DEFAULT TRUE,
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_account_preferences_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS account_security_settings (
  customer_id INT UNSIGNED NOT NULL PRIMARY KEY,
  transaction_mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE,
  totp_secret_encrypted TEXT NULL,
  last_totp_step BIGINT NOT NULL DEFAULT -1,
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  CONSTRAINT fk_account_security_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE,
  CONSTRAINT chk_account_security_mfa_secret CHECK (transaction_mfa_enabled = FALSE OR totp_secret_encrypted IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS auth_sessions (
  session_id VARCHAR(64) NOT NULL PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  customer_id INT UNSIGNED NOT NULL,
  username VARCHAR(160) NULL,
  device_label VARCHAR(200) NOT NULL DEFAULT 'Navegador desconhecido',
  user_agent TEXT NULL,
  ip_address VARCHAR(64) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  last_seen_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  revoked_at DATETIME(6) NULL,
  KEY idx_auth_sessions_customer_created (customer_id, created_at),
  CONSTRAINT fk_auth_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_auth_sessions_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS auth_access_events (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NULL,
  customer_id INT UNSIGNED NULL,
  username VARCHAR(160) NULL,
  event_type VARCHAR(40) NOT NULL,
  success BOOLEAN NOT NULL,
  ip_address VARCHAR(64) NULL,
  user_agent TEXT NULL,
  session_id VARCHAR(64) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_auth_access_events_customer_created (customer_id, created_at),
  KEY idx_auth_access_events_username_created (username, created_at),
  CONSTRAINT fk_auth_access_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
  CONSTRAINT fk_auth_access_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS phone_verification_challenges (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  phone_e164 VARCHAR(16) NOT NULL,
  code_hmac VARCHAR(64) NOT NULL,
  failed_attempts INT NOT NULL DEFAULT 0,
  expires_at DATETIME(6) NOT NULL,
  consumed_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_phone_challenges_customer_created (customer_id, created_at),
  CONSTRAINT fk_phone_challenges_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE,
  CONSTRAINT chk_phone_challenges_failed_attempts CHECK (failed_attempts >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS scheduled_transfers (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  source_account_id INT UNSIGNED NOT NULL,
  dest_account_id INT UNSIGNED NOT NULL,
  amount_cents BIGINT NOT NULL,
  scheduled_for DATETIME(6) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'scheduled',
  idempotency_key VARCHAR(128) NULL,
  failure_reason VARCHAR(100) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  executed_at DATETIME(6) NULL,
  cancelled_at DATETIME(6) NULL,
  UNIQUE KEY uq_scheduled_transfer_idempotency (source_account_id, idempotency_key),
  KEY idx_scheduled_transfers_due (status, scheduled_for, id),
  KEY idx_scheduled_customer_time (customer_id, scheduled_for, id),
  CONSTRAINT fk_scheduled_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE,
  CONSTRAINT fk_scheduled_source FOREIGN KEY (source_account_id) REFERENCES accounts(id),
  CONSTRAINT fk_scheduled_dest FOREIGN KEY (dest_account_id) REFERENCES accounts(id),
  CONSTRAINT chk_scheduled_amount CHECK (amount_cents > 0),
  CONSTRAINT chk_scheduled_different_accounts CHECK (source_account_id <> dest_account_id),
  CONSTRAINT chk_scheduled_status CHECK (status IN ('scheduled', 'executed', 'failed', 'cancelled'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE SEQUENCE IF NOT EXISTS account_number_seq START WITH 6 INCREMENT BY 1;

-- Fixed demo seed, matching the HTTP integration tests.
INSERT IGNORE INTO customers (id, full_name, document_id) VALUES
 (1, 'Cliente Teste Um', '00000000101'),
 (2, 'Cliente Teste Dois', '00000000202'),
 (3, 'Cliente Teste Tres', '00000000303'),
 (4, 'Cliente Teste Quatro', '00000000404'),
 (5, 'Cliente Teste Cinco', '00000000505'),
 (6, 'Sistema de Pagamentos (Billers)', '00000000000');

INSERT IGNORE INTO users (id, customer_id, username, password_hash, auth_provider) VALUES
 (1, 1, 'cliente1', '$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy', 'local'),
 (2, 2, 'cliente2', '$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy', 'local'),
 (3, 3, 'cliente3', '$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy', 'local'),
 (4, 4, 'cliente4', '$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy', 'local'),
 (5, 5, 'cliente5', '$2b$10$0p/PSJw7ywK2trOT2CU0g.iBV8CKwfLOLABiGEbSWmSmRzd.Lg1dy', 'local');

INSERT IGNORE INTO accounts (id, customer_id, account_number, balance_cents, status) VALUES
 (1, 1, '00001-1', 500000, 'active'),
 (2, 2, '00002-2', 350000, 'active'),
 (3, 3, '00003-3', 1200000, 'active'),
 (4, 4, '00004-4', 75000, 'active'),
 (5, 5, '00005-5', 2000000, 'active'),
 (6, 6, 'BILLERS-0', 0, 'active');

INSERT IGNORE INTO pix_keys (account_id, key_type, key_value) VALUES
 (1, 'cpf', '00000000101'), (1, 'email', 'cliente1@aurora.test'),
 (2, 'cpf', '00000000202'), (2, 'email', 'cliente2@aurora.test'),
 (3, 'cpf', '00000000303'), (3, 'email', 'cliente3@aurora.test'),
 (4, 'cpf', '00000000404'), (4, 'email', 'cliente4@aurora.test'),
 (5, 'cpf', '00000000505'), (5, 'email', 'cliente5@aurora.test');
