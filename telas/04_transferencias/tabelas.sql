-- 04_transferencias | transacoes e transferencias
-- MariaDB 11.4. Executar na ordem numerica, apos criar banco_integrador.
-- Nao executar sobre tabelas existentes sem verificar compatibilidade.
USE banco_integrador;

CREATE TABLE IF NOT EXISTS transacoes (
 id_transacao BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_conta_origem BIGINT UNSIGNED NULL,
 id_conta_destino BIGINT UNSIGNED NULL,
 tipo ENUM('DEPOSITO','SAQUE','TRANSFERENCIA','PIX','PAGAMENTO','ESTORNO') NOT NULL,
 valor DECIMAL(18,2) NOT NULL,
 status ENUM('PENDENTE','CONCLUIDA','FALHOU','CANCELADA') NOT NULL DEFAULT 'PENDENTE',
 idempotency_key VARCHAR(100) NOT NULL UNIQUE,
 descricao VARCHAR(255),
 criada_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 concluida_em DATETIME NULL,
 CONSTRAINT chk_transacao_valor CHECK (valor > 0),
 CONSTRAINT chk_transacao_conta CHECK (id_conta_origem IS NOT NULL OR id_conta_destino IS NOT NULL),
 CONSTRAINT fk_transacao_origem FOREIGN KEY (id_conta_origem) REFERENCES contas(id_conta),
 CONSTRAINT fk_transacao_destino FOREIGN KEY (id_conta_destino) REFERENCES contas(id_conta),
 INDEX idx_transacao_origem_data (id_conta_origem, criada_em),
 INDEX idx_transacao_destino_data (id_conta_destino, criada_em)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS transferencias (
 id_transferencia BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_transacao BIGINT UNSIGNED NOT NULL UNIQUE,
 id_conta_origem BIGINT UNSIGNED NOT NULL,
 id_conta_destino BIGINT UNSIGNED NOT NULL,
 criada_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT chk_transferencia_contas CHECK (id_conta_origem <> id_conta_destino),
 CONSTRAINT fk_transferencia_transacao FOREIGN KEY (id_transacao) REFERENCES transacoes(id_transacao),
 CONSTRAINT fk_transferencia_origem FOREIGN KEY (id_conta_origem) REFERENCES contas(id_conta),
 CONSTRAINT fk_transferencia_destino FOREIGN KEY (id_conta_destino) REFERENCES contas(id_conta)
) ENGINE=InnoDB;
