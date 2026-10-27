-- 06_pagamentos | pagamentos
-- MariaDB 11.4. Executar na ordem numerica, apos criar banco_integrador.
-- Nao executar sobre tabelas existentes sem verificar compatibilidade.
USE banco_integrador;

CREATE TABLE IF NOT EXISTS pagamentos (
 id_pagamento BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_transacao BIGINT UNSIGNED NOT NULL UNIQUE,
 codigo_barras VARCHAR(100) NULL,
 beneficiario VARCHAR(150) NOT NULL,
 vencimento DATE NULL,
 pago_em DATETIME NULL,
 CONSTRAINT fk_pagamento_transacao FOREIGN KEY (id_transacao) REFERENCES transacoes(id_transacao)
) ENGINE=InnoDB;
