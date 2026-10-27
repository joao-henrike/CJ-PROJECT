-- 09_seguranca | auditoria
-- MariaDB 11.4. Executar na ordem numerica, apos criar banco_integrador.
-- Nao executar sobre tabelas existentes sem verificar compatibilidade.
USE banco_integrador;

CREATE TABLE IF NOT EXISTS logs_auditoria (
 id_log BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_usuario BIGINT UNSIGNED NULL,
 acao VARCHAR(100) NOT NULL,
 entidade VARCHAR(80) NOT NULL,
 id_registro VARCHAR(80) NULL,
 resultado ENUM('SUCESSO','FALHA') NOT NULL,
 ip_origem VARCHAR(45) NULL,
 detalhes JSON NULL,
 criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT fk_auditoria_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario) ON DELETE SET NULL,
 INDEX idx_auditoria_data (criado_em),
 INDEX idx_auditoria_usuario_data (id_usuario, criado_em)
) ENGINE=InnoDB;
