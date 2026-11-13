-- CJ-PROJECT: staff administration. Idempotent; no default privileged user.
CREATE TABLE IF NOT EXISTS staff_roles (
 user_id INT UNSIGNED NOT NULL PRIMARY KEY,
 role VARCHAR(16) NOT NULL,
 enabled BOOLEAN NOT NULL DEFAULT TRUE,
 granted_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 CONSTRAINT fk_staff_user FOREIGN KEY (user_id) REFERENCES users(id),
 CONSTRAINT chk_staff_role CHECK (role IN ('manager','supervisor'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS admin_stepups (
 session_id VARCHAR(64) NOT NULL PRIMARY KEY,
 user_id INT UNSIGNED NOT NULL,
 expires_at DATETIME(6) NOT NULL,
 CONSTRAINT fk_stepup_session FOREIGN KEY (session_id) REFERENCES auth_sessions(session_id) ON DELETE CASCADE,
 CONSTRAINT fk_stepup_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS admin_cases (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
 account_id INT UNSIGNED NOT NULL,
 requested_by INT UNSIGNED NOT NULL,
 reviewed_by INT UNSIGNED NULL,
 case_ref VARCHAR(32) NOT NULL,
 reason_code VARCHAR(32) NOT NULL,
 decision_reason VARCHAR(32) NULL,
 action VARCHAR(16) NOT NULL,
 status VARCHAR(16) NOT NULL,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 reviewed_at DATETIME(6) NULL,
 KEY idx_admin_cases_queue (action,status,created_at),
 KEY idx_admin_cases_account (account_id,created_at),
 CONSTRAINT fk_admin_case_account FOREIGN KEY (account_id) REFERENCES accounts(id),
 CONSTRAINT fk_admin_case_requester FOREIGN KEY (requested_by) REFERENCES users(id),
 CONSTRAINT fk_admin_case_reviewer FOREIGN KEY (reviewed_by) REFERENCES users(id),
 CONSTRAINT chk_admin_case_action CHECK (action IN ('freeze','unfreeze')),
 CONSTRAINT chk_admin_case_status CHECK (status IN ('completed','pending','approved','rejected'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS admin_audit_events (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
 actor_user_id INT UNSIGNED NOT NULL,
 session_id VARCHAR(64) NOT NULL,
 action VARCHAR(32) NOT NULL,
 target_account_id INT UNSIGNED NULL,
 case_ref VARCHAR(32) NULL,
 reason_code VARCHAR(32) NULL,
 outcome VARCHAR(20) NOT NULL DEFAULT 'ok',
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 KEY idx_admin_audit_lookup (actor_user_id,session_id,target_account_id,created_at),
 KEY idx_admin_audit_recent (created_at,id),
 CONSTRAINT fk_admin_audit_user FOREIGN KEY (actor_user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
