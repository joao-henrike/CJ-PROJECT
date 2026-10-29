-- 02_login | usuarios e sessoes
-- MariaDB 11.4. Executar na ordem numerica, apos criar banco_integrador.
-- Nao executar sobre tabelas existentes sem verificar compatibilidade.
USE banco_integrador;

CREATE TABLE IF NOT EXISTS usuarios (
 id_usuario BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_cliente BIGINT UNSIGNED NOT NULL UNIQUE,
 login VARCHAR(100) NOT NULL UNIQUE,
 senha_hash VARCHAR(255) NOT NULL,
 status ENUM('ATIVO','BLOQUEADO','INATIVO') NOT NULL DEFAULT 'ATIVO',
 data_criacao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT fk_usuario_cliente FOREIGN KEY (id_cliente) REFERENCES clientes(id_cliente)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS sessoes (
 id_sessao BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_usuario BIGINT UNSIGNED NOT NULL,
 token_hash CHAR(64) NOT NULL UNIQUE,
 criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 expira_em DATETIME NOT NULL,
 revogado_em DATETIME NULL,
 CONSTRAINT fk_sessao_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario),
 INDEX idx_sessao_expiracao (expira_em)
) ENGINE=InnoDB;
