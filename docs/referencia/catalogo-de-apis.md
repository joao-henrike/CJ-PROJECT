# CJ-PROJECT — todas as rotas FastAPI e esquema SQL da main

> Auditoria de código da main em 16/11/2026. **Implementação declarada, não teste de execução.** Os métodos abaixo são roteadores internos, transformados pelos prefixos do gateway. As operações são de laboratório, não transferências bancárias reais.

## 1. Fluxos e roteamento

Firefox `https://cjbank.com` → `tls-edge:443` → `firewall:8082` → `gateway:80`; prefixos `/api/auth`, `/api/accounts`, `/api/payments` removidos pelo gateway. `/api/pix/*` é enviado a `/pix/*` no `accounts-api`. `payments-service` aciona `accounts-api` internamente por HTTP; somente o MariaDB contém o ledger.

## 2. Inventário de endpoints
### Autenticação — [`apps/backend/auth-service/auth_service/routes.py`](../../apps/backend/auth-service/auth_service/routes.py)

| Método | URL pública esperada (gateway) | Handler Python |
| --- | --- | --- |
| `GET` | `/api/auth/health` | `health` |
| `POST` | `/api/auth/login` | `login` |
| `POST` | `/api/auth/signup` | `signup` |
| `PUT` | `/api/auth/password` | `change_password` |
| `GET` | `/api/auth/google` | `google_login` |
| `GET` | `/api/auth/google/callback` | `google_callback` |

### Contas e Pix — [`apps/backend/accounts-api/accounts_api/routes.py`](../../apps/backend/accounts-api/accounts_api/routes.py)

| Método | URL pública esperada (gateway) | Handler Python |
| --- | --- | --- |
| `GET` | `/api/accounts/health` | `health` |
| `GET` | `/api/accounts/balance/me` | `balance_me` |
| `GET` | `/api/accounts/me` | `me` |
| `GET` | `/api/accounts/transactions` | `list_transactions` |
| `GET` | `/api/accounts/lookup/{identifier}` | `lookup` |
| `GET` | `/api/accounts/transactions/{id}` | `transaction_detail` |
| `POST` | `/api/accounts/transfers` | `create_transfer` |
| `GET` | `/api/accounts/pix/keys` | `list_pix_keys` |
| `POST` | `/api/accounts/pix/keys` | `create_pix_key` |
| `DELETE` | `/api/accounts/pix/keys/{key_id}` | `delete_pix_key` |
| `POST` | `/api/accounts/pix/transfers` | `pix_transfer` |
| `GET` | `/api/accounts/cards` | `list_cards` |
| `POST` | `/api/accounts/cards` | `create_card` |
| `POST` | `/api/accounts/cards/{card_id}/status` | `update_card_status` |
| `POST` | `/api/accounts/cards/payments` | `create_nfc_card_payment` |

### Extensões, segurança e agendamentos — [`apps/backend/accounts-api/accounts_api/banking_extras.py`](../../apps/backend/accounts-api/accounts_api/banking_extras.py)

| Método | URL pública esperada (gateway) | Handler Python |
| --- | --- | --- |
| `GET` | `/api/accounts/security/settings` | `get_security_settings` |
| `PUT` | `/api/accounts/security/settings` | `update_security_settings` |
| `POST` | `/api/accounts/security/phone/send-code` | `send_phone_verification_code` |
| `POST` | `/api/accounts/security/phone/verify` | `verify_phone` |
| `GET` | `/api/accounts/security/mfa` | `get_mfa_status` |
| `POST` | `/api/accounts/security/mfa/setup` | `setup_mfa` |
| `POST` | `/api/accounts/security/mfa/enable` | `enable_mfa` |
| `DELETE` | `/api/accounts/security/mfa` | `disable_mfa` |
| `GET` | `/api/accounts/security/sessions` | `list_sessions` |
| `DELETE` | `/api/accounts/security/sessions/{session_id}` | `revoke_session` |
| `GET` | `/api/accounts/security/access-history` | `access_history` |
| `POST` | `/api/accounts/scheduled-transfers` | `schedule_transfer` |
| `GET` | `/api/accounts/scheduled-transfers` | `list_scheduled_transfers` |
| `DELETE` | `/api/accounts/scheduled-transfers/{transfer_id}` | `cancel_scheduled_transfer` |

### Administração — [`apps/backend/accounts-api/accounts_api/admin.py`](../../apps/backend/accounts-api/accounts_api/admin.py)

| Método | URL pública esperada (gateway) | Handler Python |
| --- | --- | --- |
| `GET` | `/api/accounts/admin/me` | `me` |
| `POST` | `/api/accounts/admin/step-up` | `step_up` |
| `DELETE` | `/api/accounts/admin/step-up` | `leave` |
| `POST` | `/api/accounts/admin/lookup` | `lookup` |
| `POST` | `/api/accounts/admin/accounts/{account_id}/freeze` | `freeze` |
| `POST` | `/api/accounts/admin/accounts/{account_id}/unfreeze-requests` | `request_release` |
| `GET` | `/api/accounts/admin/unfreeze-requests` | `pending` |
| `POST` | `/api/accounts/admin/unfreeze-requests/{case_id}/decision` | `decide` |
| `GET` | `/api/accounts/admin/audit` | `audit_recent` |

### Pagamentos — [`apps/backend/payments-service/payments_service/routes.py`](../../apps/backend/payments-service/payments_service/routes.py)

| Método | URL pública esperada (gateway) | Handler Python |
| --- | --- | --- |
| `GET` | `/api/payments/health` | `health` |
| `POST` | `/api/payments/create` | `create_payment` |

**Quantidade de decoradores de rotas identificados:** 46. Rotas internas `/health` e `/metrics` têm política diferente na borda pública. A autorização de cada rota depende de JWT, sessão, TOTP e/ou role; confirme o decorador e o serviço correspondente antes de testar.

## 3. Esquema completo em nível de coluna e constraint

### [`db/mariadb/001_schema.sql`](../../db/mariadb/001_schema.sql)

#### `customers`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `full_name` | `VARCHAR(120) NOT NULL` |
| `document_id` | `VARCHAR(20) NULL` |
| `contact_email` | `VARCHAR(160) NULL` |
| `phone_e164` | `VARCHAR(16) NULL` |
| `phone_verified` | `BOOLEAN NOT NULL DEFAULT FALSE` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `UNIQUE KEY uq_customers_document_id (document_id)`; `KEY idx_customers_full_name (full_name)`

#### `users`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `customer_id` | `INT UNSIGNED NOT NULL` |
| `username` | `VARCHAR(60) NULL` |
| `password_hash` | `VARCHAR(200) NULL` |
| `auth_provider` | `VARCHAR(20) NOT NULL DEFAULT 'local'` |
| `google_sub` | `VARCHAR(255) NULL` |
| `email` | `VARCHAR(160) NULL` |
| `email_verified` | `BOOLEAN NOT NULL DEFAULT FALSE` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `UNIQUE KEY uq_users_username (username)`; `UNIQUE KEY uq_users_google_sub (google_sub)`; `UNIQUE KEY uq_users_email (email)`; `KEY idx_users_customer_id (customer_id)`; `CONSTRAINT fk_users_customer FOREIGN KEY (customer_id) REFERENCES customers(id)`; `CONSTRAINT chk_auth_provider CHECK (auth_provider IN ('local', 'google'))`; `CONSTRAINT chk_local_credentials CHECK (auth_provider <> 'local' OR (username IS NOT NULL AND password_hash IS NOT NULL))`; `CONSTRAINT chk_google_credentials CHECK (auth_provider <> 'google' OR google_sub IS NOT NULL)`

#### `accounts`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `customer_id` | `INT UNSIGNED NULL` |
| `account_number` | `VARCHAR(20) NOT NULL` |
| `balance_cents` | `BIGINT NOT NULL DEFAULT 0` |
| `blocked_balance_cents` | `BIGINT NOT NULL DEFAULT 0` |
| `status` | `VARCHAR(20) NOT NULL DEFAULT 'active'` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `UNIQUE KEY uq_accounts_account_number (account_number)`; `KEY idx_accounts_customer_id (customer_id)`; `CONSTRAINT fk_accounts_customer FOREIGN KEY (customer_id) REFERENCES customers(id)`; `CONSTRAINT chk_accounts_blocked_balance CHECK (blocked_balance_cents >= 0 AND blocked_balance_cents <= balance_cents)`

#### `transactions`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `source_account_id` | `INT UNSIGNED NULL` |
| `dest_account_id` | `INT UNSIGNED NULL` |
| `amount_cents` | `BIGINT NOT NULL` |
| `kind` | `VARCHAR(32) NOT NULL` |
| `status` | `VARCHAR(20) NOT NULL` |
| `failure_reason` | `VARCHAR(100) NULL` |
| `idempotency_key` | `VARCHAR(128) NULL` |
| `biller_name` | `VARCHAR(120) NULL` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `UNIQUE KEY uq_transactions_source_idempotency (source_account_id, idempotency_key)`; `KEY idx_transactions_created_at (created_at)`; `KEY idx_transactions_status (status)`; `KEY idx_transactions_source_created (source_account_id, created_at)`; `KEY idx_transactions_dest_created (dest_account_id, created_at)`; `CONSTRAINT fk_transactions_source FOREIGN KEY (source_account_id) REFERENCES accounts(id)`; `CONSTRAINT fk_transactions_dest FOREIGN KEY (dest_account_id) REFERENCES accounts(id)`; `CONSTRAINT chk_transactions_amount CHECK (amount_cents > 0)`

#### `pix_keys`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `account_id` | `INT UNSIGNED NOT NULL` |
| `key_type` | `VARCHAR(20) NOT NULL` |
| `key_value` | `VARCHAR(120) NOT NULL` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `UNIQUE KEY uq_pix_keys_key_value (key_value)`; `KEY idx_pix_keys_account_type (account_id, key_type)`; `CONSTRAINT fk_pix_keys_account FOREIGN KEY (account_id) REFERENCES accounts(id)`

#### `payment_cards`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `account_id` | `INT UNSIGNED NOT NULL` |
| `card_type` | `VARCHAR(16) NOT NULL DEFAULT 'virtual'` |
| `brand` | `VARCHAR(20) NOT NULL DEFAULT 'AURORA'` |
| `last_four` | `CHAR(4) NOT NULL` |
| `status` | `VARCHAR(16) NOT NULL DEFAULT 'active'` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |
| `expires_at` | `DATETIME(6) NOT NULL DEFAULT (CURRENT_TIMESTAMP(6) + INTERVAL 4 YEAR)` |

**Índices, checks e relacionamentos:** `KEY idx_payment_cards_account_created (account_id, created_at)`; `CONSTRAINT fk_payment_cards_account FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE`; `CONSTRAINT chk_payment_cards_type CHECK (card_type = 'virtual')`; `CONSTRAINT chk_payment_cards_status CHECK (status IN ('active', 'frozen'))`; `CONSTRAINT chk_payment_cards_last_four CHECK (last_four REGEXP '^[0-9]{4}$')`

#### `account_preferences`

| Campo | Tipo e restrições |
| --- | --- |
| `customer_id` | `INT UNSIGNED NOT NULL PRIMARY KEY` |
| `email_notifications` | `BOOLEAN NOT NULL DEFAULT TRUE` |
| `sms_notifications` | `BOOLEAN NOT NULL DEFAULT FALSE` |
| `login_alerts` | `BOOLEAN NOT NULL DEFAULT TRUE` |
| `transfer_alerts` | `BOOLEAN NOT NULL DEFAULT TRUE` |
| `updated_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `CONSTRAINT fk_account_preferences_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE`

#### `account_security_settings`

| Campo | Tipo e restrições |
| --- | --- |
| `customer_id` | `INT UNSIGNED NOT NULL PRIMARY KEY` |
| `transaction_mfa_enabled` | `BOOLEAN NOT NULL DEFAULT FALSE` |
| `totp_secret_encrypted` | `TEXT NULL` |
| `last_totp_step` | `BIGINT NOT NULL DEFAULT -1` |
| `updated_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `CONSTRAINT fk_account_security_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE`; `CONSTRAINT chk_account_security_mfa_secret CHECK (transaction_mfa_enabled = FALSE OR totp_secret_encrypted IS NOT NULL)`

#### `auth_sessions`

| Campo | Tipo e restrições |
| --- | --- |
| `session_id` | `VARCHAR(64) NOT NULL PRIMARY KEY` |
| `user_id` | `INT UNSIGNED NOT NULL` |
| `customer_id` | `INT UNSIGNED NOT NULL` |
| `username` | `VARCHAR(160) NULL` |
| `device_label` | `VARCHAR(200) NOT NULL DEFAULT 'Navegador desconhecido'` |
| `user_agent` | `TEXT NULL` |
| `ip_address` | `VARCHAR(64) NULL` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |
| `last_seen_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |
| `revoked_at` | `DATETIME(6) NULL` |

**Índices, checks e relacionamentos:** `KEY idx_auth_sessions_customer_created (customer_id, created_at)`; `CONSTRAINT fk_auth_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE`; `CONSTRAINT fk_auth_sessions_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE`

#### `auth_access_events`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `user_id` | `INT UNSIGNED NULL` |
| `customer_id` | `INT UNSIGNED NULL` |
| `username` | `VARCHAR(160) NULL` |
| `event_type` | `VARCHAR(40) NOT NULL` |
| `success` | `BOOLEAN NOT NULL` |
| `ip_address` | `VARCHAR(64) NULL` |
| `user_agent` | `TEXT NULL` |
| `session_id` | `VARCHAR(64) NULL` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `KEY idx_auth_access_events_customer_created (customer_id, created_at)`; `KEY idx_auth_access_events_username_created (username, created_at)`; `CONSTRAINT fk_auth_access_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL`; `CONSTRAINT fk_auth_access_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL`

#### `phone_verification_challenges`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `customer_id` | `INT UNSIGNED NOT NULL` |
| `phone_e164` | `VARCHAR(16) NOT NULL` |
| `code_hmac` | `VARCHAR(64) NOT NULL` |
| `failed_attempts` | `INT NOT NULL DEFAULT 0` |
| `expires_at` | `DATETIME(6) NOT NULL` |
| `consumed_at` | `DATETIME(6) NULL` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `KEY idx_phone_challenges_customer_created (customer_id, created_at)`; `CONSTRAINT fk_phone_challenges_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE`; `CONSTRAINT chk_phone_challenges_failed_attempts CHECK (failed_attempts >= 0)`

#### `scheduled_transfers`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `customer_id` | `INT UNSIGNED NOT NULL` |
| `source_account_id` | `INT UNSIGNED NOT NULL` |
| `dest_account_id` | `INT UNSIGNED NOT NULL` |
| `amount_cents` | `BIGINT NOT NULL` |
| `scheduled_for` | `DATETIME(6) NOT NULL` |
| `status` | `VARCHAR(20) NOT NULL DEFAULT 'scheduled'` |
| `idempotency_key` | `VARCHAR(128) NULL` |
| `failure_reason` | `VARCHAR(100) NULL` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |
| `executed_at` | `DATETIME(6) NULL` |
| `cancelled_at` | `DATETIME(6) NULL` |

**Índices, checks e relacionamentos:** `UNIQUE KEY uq_scheduled_transfer_idempotency (source_account_id, idempotency_key)`; `KEY idx_scheduled_transfers_due (status, scheduled_for, id)`; `CONSTRAINT fk_scheduled_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE`; `CONSTRAINT fk_scheduled_source FOREIGN KEY (source_account_id) REFERENCES accounts(id)`; `CONSTRAINT fk_scheduled_dest FOREIGN KEY (dest_account_id) REFERENCES accounts(id)`; `CONSTRAINT chk_scheduled_amount CHECK (amount_cents > 0)`; `CONSTRAINT chk_scheduled_different_accounts CHECK (source_account_id <> dest_account_id)`; `CONSTRAINT chk_scheduled_status CHECK (status IN ('scheduled', 'executed', 'failed', 'cancelled'))`

### [`db/mariadb/004_staff_admin.sql`](../../db/mariadb/004_staff_admin.sql)

#### `staff_roles`

| Campo | Tipo e restrições |
| --- | --- |
| `user_id` | `INT UNSIGNED NOT NULL PRIMARY KEY` |
| `role` | `VARCHAR(16) NOT NULL` |
| `enabled` | `BOOLEAN NOT NULL DEFAULT TRUE` |
| `granted_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `CONSTRAINT fk_staff_user FOREIGN KEY (user_id) REFERENCES users(id)`; `CONSTRAINT chk_staff_role CHECK (role IN ('manager','supervisor'))`

#### `admin_stepups`

| Campo | Tipo e restrições |
| --- | --- |
| `session_id` | `VARCHAR(64) NOT NULL PRIMARY KEY` |
| `user_id` | `INT UNSIGNED NOT NULL` |
| `expires_at` | `DATETIME(6) NOT NULL` |

**Índices, checks e relacionamentos:** `CONSTRAINT fk_stepup_session FOREIGN KEY (session_id) REFERENCES auth_sessions(session_id) ON DELETE CASCADE`; `CONSTRAINT fk_stepup_user FOREIGN KEY (user_id) REFERENCES users(id)`

#### `admin_cases`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `account_id` | `INT UNSIGNED NOT NULL` |
| `requested_by` | `INT UNSIGNED NOT NULL` |
| `reviewed_by` | `INT UNSIGNED NULL` |
| `case_ref` | `VARCHAR(32) NOT NULL` |
| `reason_code` | `VARCHAR(32) NOT NULL` |
| `decision_reason` | `VARCHAR(32) NULL` |
| `action` | `VARCHAR(16) NOT NULL` |
| `status` | `VARCHAR(16) NOT NULL` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |
| `reviewed_at` | `DATETIME(6) NULL` |

**Índices, checks e relacionamentos:** `KEY idx_admin_cases_queue (action,status,created_at)`; `KEY idx_admin_cases_account (account_id,created_at)`; `CONSTRAINT fk_admin_case_account FOREIGN KEY (account_id) REFERENCES accounts(id)`; `CONSTRAINT fk_admin_case_requester FOREIGN KEY (requested_by) REFERENCES users(id)`; `CONSTRAINT fk_admin_case_reviewer FOREIGN KEY (reviewed_by) REFERENCES users(id)`; `CONSTRAINT chk_admin_case_action CHECK (action IN ('freeze','unfreeze'))`; `CONSTRAINT chk_admin_case_status CHECK (status IN ('completed','pending','approved','rejected'))`

#### `admin_audit_events`

| Campo | Tipo e restrições |
| --- | --- |
| `id` | `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY` |
| `actor_user_id` | `INT UNSIGNED NOT NULL` |
| `session_id` | `VARCHAR(64) NOT NULL` |
| `action` | `VARCHAR(32) NOT NULL` |
| `target_account_id` | `INT UNSIGNED NULL` |
| `case_ref` | `VARCHAR(32) NULL` |
| `reason_code` | `VARCHAR(32) NULL` |
| `outcome` | `VARCHAR(20) NOT NULL DEFAULT 'ok'` |
| `created_at` | `DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)` |

**Índices, checks e relacionamentos:** `KEY idx_admin_audit_lookup (actor_user_id,session_id,target_account_id,created_at)`; `KEY idx_admin_audit_recent (created_at,id)`; `CONSTRAINT fk_admin_audit_user FOREIGN KEY (actor_user_id) REFERENCES users(id)`

**Total de tabelas encontradas:** 16. `001_schema.sql` também contém sequência `account_number_seq` e seeds de clientes, contas e chaves Pix **fictícias**. `004_staff_admin.sql` não atribui gerente padrão.

## 4. Onde cada funcionalidade é aplicada

| Área | Componentes | Fonte persistente |
| --- | --- | --- |
| Cadastro, login e OAuth Google opcional | `auth_service/routes.py`, `services.py`, `google_oauth.py` | `users`, `customers`, `auth_sessions`, `auth_access_events` |
| Perfil, extrato e transferências | `accounts_api/routes.py`, `services.py`, `repositories.py` | `accounts`, `transactions` |
| Pix simulado | `accounts_api/pix.py` e rotas `/pix/*` | `pix_keys`, `transactions` |
| Pagamento simulado | `payments_service/*` via Accounts HTTP | `transactions` no MariaDB |
| Cartões virtuais/NFC demonstrativo | `accounts_api/cards.py`, `routes.py` e app mobile | `payment_cards`, `transactions` |
| MFA TOTP, telefone, sessões, preferências | `accounts_api/banking_extras.py` | `account_security_settings`, `phone_verification_challenges`, `auth_sessions`, `account_preferences` |
| Transferências agendadas | `accounts_api/banking_extras.py` / worker por processo | `scheduled_transfers` |
| Console gerencial e auditoria | `accounts_api/admin.py` | `staff_roles`, `admin_stepups`, `admin_cases`, `admin_audit_events` |

## 5. Regras de banco e segurança

- `002_app_role.sh`: usuário `bank_app` com SELECT/INSERT/UPDATE/DELETE no banco da aplicação; senha hexadecimal necessária.
- `003_zabbix_monitor.sh`: usuário `zbx_monitor` com privilégios específicos de monitoramento; não é usuário do ledger.
- Scripts em `/docker-entrypoint-initdb.d` rodam na primeira inicialização de volume novo; não equivalem a migrations contínuas em bases antigas.
- JWT HS256 com expiração padrão de 1h; state OAuth separado, bcrypt e sessão revogável; middlewares limitam body a 100 KiB e registram métricas por rota.
- Worker de agendamento inicia em cada instância de `accounts-api`; testes de concorrência/bloqueio SQL são necessários para validar sem dupla execução.
- `load-generator` produz operações e erros sintéticos no ledger; não executar contra dados que não sejam de demonstração.
- O frontend usa HTML/CSS/JS estáticos, chamadas `/api/` same-origin e sessão em `sessionStorage`; `motion.js` usa IntersectionObserver e reduced-motion.

## 6. Validação e limites

Use os testes Python em banco efêmero (`infra/docker-compose.test.yml`), `scripts/validate-e2e.sh` apenas em laboratório e `scripts/test-cjbank-local.sh` para a borda TLS. O catálogo não prova migrações, login no Firefox, concorrência segura, integração OAuth, NFC no hardware ou capacidade de produção. Nunca copie senhas, JWT, chaves CA e dados pessoais para relatórios.

Referências: [Mapa de configuração](catalogo-de-configuracoes.md), [Catálogo de serviços](../aplicacao/contratos-de-servicos.md), [Inventário de arquivos](../historico/auditorias/inventario-2026-11-16.md).