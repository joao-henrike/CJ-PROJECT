-- 03_conta | contas e saldos
-- MariaDB 11.4. Executar na ordem numerica, apos criar banco_integrador.
-- Nao executar sobre tabelas existentes sem verificar compatibilidade.
USE banco_integrador;

CREATE TABLE IF NOT EXISTS contas (
 id_conta BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_cliente BIGINT UNSIGNED NOT NULL,
 agencia VARCHAR(10) NOT NULL,
 numero_conta VARCHAR(20) NOT NULL,
 tipo_conta ENUM('CORRENTE','POUPANCA') NOT NULL DEFAULT 'CORRENTE',
 status ENUM('ATIVA','BLOQUEADA','ENCERRADA') NOT NULL DEFAULT 'ATIVA',
 data_abertura DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT uk_agencia_conta UNIQUE (agencia, numero_conta),
 INDEX idx_conta_cliente (id_cliente),
 CONSTRAINT fk_conta_cliente FOREIGN KEY (id_cliente) REFERENCES clientes(id_cliente)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS saldos (
 id_conta BIGINT UNSIGNED PRIMARY KEY,
 saldo_disponivel DECIMAL(18,2) NOT NULL DEFAULT 0.00,
 atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 CONSTRAINT chk_saldo_nao_negativo CHECK (saldo_disponivel >= 0),
 CONSTRAINT fk_saldo_conta FOREIGN KEY (id_conta) REFERENCES contas(id_conta)
) ENGINE=InnoDB;
