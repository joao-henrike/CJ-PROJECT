-- Projeto Integrador | MariaDB 11.4 | Estrutura inicial
-- Executar em banco vazio. Nao contem dados pessoais ou senhas.
CREATE DATABASE IF NOT EXISTS banco_integrador CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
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

CREATE TABLE IF NOT EXISTS usuarios (
 id_usuario BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_cliente BIGINT UNSIGNED NOT NULL UNIQUE,
 login VARCHAR(100) NOT NULL UNIQUE,
 senha_hash VARCHAR(255) NOT NULL,
 status ENUM('ATIVO','BLOQUEADO','INATIVO') NOT NULL DEFAULT 'ATIVO',
 data_criacao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT fk_usuario_cliente FOREIGN KEY (id_cliente) REFERENCES clientes(id_cliente)
) ENGINE=InnoDB;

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

-- Saldos sao atualizados apenas dentro de transacoes ACID pelo backend.
CREATE TABLE IF NOT EXISTS saldos (
 id_conta BIGINT UNSIGNED PRIMARY KEY,
 saldo_disponivel DECIMAL(18,2) NOT NULL DEFAULT 0.00,
 atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 CONSTRAINT chk_saldo_nao_negativo CHECK (saldo_disponivel >= 0),
 CONSTRAINT fk_saldo_conta FOREIGN KEY (id_conta) REFERENCES contas(id_conta)
) ENGINE=InnoDB;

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

CREATE TABLE IF NOT EXISTS pagamentos (
 id_pagamento BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 id_transacao BIGINT UNSIGNED NOT NULL UNIQUE,
 codigo_barras VARCHAR(100) NULL,
 beneficiario VARCHAR(150) NOT NULL,
 vencimento DATE NULL,
 pago_em DATETIME NULL,
 CONSTRAINT fk_pagamento_transacao FOREIGN KEY (id_transacao) REFERENCES transacoes(id_transacao)
) ENGINE=InnoDB;

-- Armazene somente o hash do token da sessao, nunca o token original.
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
