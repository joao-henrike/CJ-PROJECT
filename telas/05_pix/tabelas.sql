-- 05_pix | chaves e transferencias PIX
-- MariaDB 11.4. Executar na ordem numerica, apos criar banco_integrador.
-- Nao executar sobre tabelas existentes sem verificar compatibilidade.
USE banco_integrador;

CREATE TABLE IF NOT EXISTS chaves_pix (
 id_chave BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_conta BIGINT UNSIGNED NOT NULL,
 tipo ENUM('CPF','EMAIL','TELEFONE','ALEATORIA') NOT NULL,
 chave VARCHAR(255) NOT NULL UNIQUE,
 status ENUM('ATIVA','INATIVA') NOT NULL DEFAULT 'ATIVA',
 criada_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT fk_pix_conta FOREIGN KEY (id_conta) REFERENCES contas(id_conta),
 INDEX idx_pix_conta (id_conta)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pix_transferencias (
 id_pix BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_transacao BIGINT UNSIGNED NOT NULL UNIQUE,
 id_chave_destino BIGINT UNSIGNED NULL,
 chave_destino_informada VARCHAR(255) NULL,
 txid VARCHAR(100) NOT NULL UNIQUE,
 end_to_end_id VARCHAR(100) NULL UNIQUE,
 criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT fk_pix_transacao FOREIGN KEY (id_transacao) REFERENCES transacoes(id_transacao),
 CONSTRAINT fk_pix_chave_destino FOREIGN KEY (id_chave_destino) REFERENCES chaves_pix(id_chave)
) ENGINE=InnoDB;
