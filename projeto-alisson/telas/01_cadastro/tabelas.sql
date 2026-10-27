-- 01_cadastro | clientes
-- MariaDB 11.4. Executar na ordem numerica, apos criar banco_integrador.
-- Nao executar sobre tabelas existentes sem verificar compatibilidade.
USE banco_integrador;

CREATE TABLE IF NOT EXISTS clientes (
 id_cliente BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 nome_completo VARCHAR(150) NOT NULL,
 cpf CHAR(11) NOT NULL UNIQUE,
 data_nascimento DATE NOT NULL,
 email VARCHAR(150) NOT NULL UNIQUE,
 telefone VARCHAR(20),
 data_cadastro DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 status ENUM('ATIVO','INATIVO') NOT NULL DEFAULT 'ATIVO',
 CONSTRAINT chk_cliente_cpf CHECK (cpf REGEXP '^[0-9]{11}$')
) ENGINE=InnoDB;
