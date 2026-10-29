-- Operacoes financeiras atomicas; executar apos 01_estrutura_banco.sql
USE banco_integrador;
DELIMITER //
CREATE OR REPLACE PROCEDURE sp_transferir(
 IN p_origem BIGINT UNSIGNED,
 IN p_destino BIGINT UNSIGNED,
 IN p_valor DECIMAL(18,2),
 IN p_idempotency_key VARCHAR(100)
)
BEGIN
 DECLARE v_saldo DECIMAL(18,2);
 DECLARE v_status_origem VARCHAR(20);
 DECLARE v_status_destino VARCHAR(20);
 DECLARE v_transacao BIGINT UNSIGNED;
 DECLARE v_primeira BIGINT UNSIGNED;
 DECLARE v_segunda BIGINT UNSIGNED;
 DECLARE v_dummy BIGINT UNSIGNED;
 DECLARE EXIT HANDLER FOR SQLEXCEPTION
 BEGIN
   ROLLBACK;
   RESIGNAL;
 END;
 IF p_origem IS NULL OR p_destino IS NULL OR p_origem = p_destino
    OR p_valor IS NULL OR p_valor <= 0 OR p_idempotency_key IS NULL OR CHAR_LENGTH(TRIM(p_idempotency_key)) = 0 THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Parametros invalidos';
 END IF;
 SET v_primeira = LEAST(p_origem, p_destino);
 SET v_segunda = GREATEST(p_origem, p_destino);
 START TRANSACTION;
 -- Ordem fixa de bloqueio reduz deadlocks em transferencias simultaneas.
 SELECT id_conta INTO v_dummy FROM contas WHERE id_conta = v_primeira FOR UPDATE;
 SELECT id_conta INTO v_dummy FROM contas WHERE id_conta = v_segunda FOR UPDATE;
 SELECT status INTO v_status_origem FROM contas WHERE id_conta = p_origem;
 SELECT status INTO v_status_destino FROM contas WHERE id_conta = p_destino;
 IF v_status_origem IS NULL OR v_status_destino IS NULL OR v_status_origem <> 'ATIVA' OR v_status_destino <> 'ATIVA' THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Conta inexistente ou inativa';
 END IF;
 SELECT saldo_disponivel INTO v_saldo FROM saldos WHERE id_conta = p_origem FOR UPDATE;
 IF v_saldo IS NULL OR v_saldo < p_valor THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Saldo insuficiente';
 END IF;
 UPDATE saldos SET saldo_disponivel = saldo_disponivel - p_valor WHERE id_conta = p_origem;
 UPDATE saldos SET saldo_disponivel = saldo_disponivel + p_valor WHERE id_conta = p_destino;
 IF ROW_COUNT() <> 1 THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Saldo destino nao inicializado';
 END IF;
 INSERT INTO transacoes (id_conta_origem,id_conta_destino,tipo,valor,status,idempotency_key,concluida_em)
 VALUES (p_origem,p_destino,'TRANSFERENCIA',p_valor,'CONCLUIDA',p_idempotency_key,NOW());
 SET v_transacao = LAST_INSERT_ID();
 INSERT INTO transferencias (id_transacao,id_conta_origem,id_conta_destino)
 VALUES (v_transacao,p_origem,p_destino);
 COMMIT;
 SELECT v_transacao AS id_transacao, 'CONCLUIDA' AS status;
END//
DELIMITER ;
-- A chave de idempotencia unica impede duplicidade: uma repeticao gera erro, sem debito.
-- Em producao, backend deve tratar duplicate key e consultar transacao existente.

-- PIX simulado: transferencia atomica entre contas internas, sem conexao ao SPI.
-- Repeticoes de idempotency_key ou txid geram erro UNIQUE e rollback.
DELIMITER //
CREATE OR REPLACE PROCEDURE sp_transferir_pix(
 IN p_origem BIGINT UNSIGNED,
 IN p_chave_destino VARCHAR(255),
 IN p_valor DECIMAL(18,2),
 IN p_idempotency_key VARCHAR(100),
 IN p_txid VARCHAR(100)
)
BEGIN
 DECLARE v_destino BIGINT UNSIGNED DEFAULT NULL;
 DECLARE v_primeira BIGINT UNSIGNED;
 DECLARE v_segunda BIGINT UNSIGNED;
 DECLARE v_dummy BIGINT UNSIGNED;
 DECLARE v_status_origem VARCHAR(20);
 DECLARE v_status_destino VARCHAR(20);
 DECLARE v_saldo DECIMAL(18,2);
 DECLARE v_id_chave BIGINT UNSIGNED;
 DECLARE v_transacao BIGINT UNSIGNED;
 DECLARE EXIT HANDLER FOR SQLEXCEPTION
 BEGIN
  ROLLBACK;
  RESIGNAL;
 END;
 IF p_origem IS NULL OR p_valor IS NULL OR p_valor <= 0
    OR p_chave_destino IS NULL OR TRIM(p_chave_destino) = ''
    OR p_idempotency_key IS NULL OR TRIM(p_idempotency_key) = ''
    OR p_txid IS NULL OR TRIM(p_txid) = '' THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Parametros invalidos';
 END IF;
 START TRANSACTION;
 SELECT id_chave, id_conta INTO v_id_chave, v_destino
 FROM chaves_pix WHERE chave = p_chave_destino AND status = 'ATIVA' FOR UPDATE;
 IF v_destino IS NULL OR p_origem = v_destino THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Chave invalida ou mesma conta';
 END IF;
 SET v_primeira = LEAST(p_origem, v_destino);
 SET v_segunda = GREATEST(p_origem, v_destino);
 SELECT id_conta INTO v_dummy FROM contas WHERE id_conta = v_primeira FOR UPDATE;
 SELECT id_conta INTO v_dummy FROM contas WHERE id_conta = v_segunda FOR UPDATE;
 SELECT status INTO v_status_origem FROM contas WHERE id_conta = p_origem;
 SELECT status INTO v_status_destino FROM contas WHERE id_conta = v_destino;
 IF v_status_origem IS NULL OR v_status_destino IS NULL
    OR v_status_origem <> 'ATIVA' OR v_status_destino <> 'ATIVA' THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Conta inexistente ou inativa';
 END IF;
 SELECT saldo_disponivel INTO v_saldo FROM saldos WHERE id_conta = p_origem FOR UPDATE;
 IF v_saldo IS NULL OR v_saldo < p_valor THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Saldo insuficiente';
 END IF;
 UPDATE saldos SET saldo_disponivel = saldo_disponivel - p_valor WHERE id_conta = p_origem;
 UPDATE saldos SET saldo_disponivel = saldo_disponivel + p_valor WHERE id_conta = v_destino;
 IF ROW_COUNT() <> 1 THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Saldo destino nao inicializado';
 END IF;
 INSERT INTO transacoes
 (id_conta_origem,id_conta_destino,tipo,valor,status,idempotency_key,concluida_em)
 VALUES (p_origem,v_destino,'PIX',p_valor,'CONCLUIDA',p_idempotency_key,NOW());
 SET v_transacao = LAST_INSERT_ID();
 INSERT INTO pix_transferencias
 (id_transacao,id_chave_destino,chave_destino_informada,txid)
 VALUES (v_transacao,v_id_chave,p_chave_destino,p_txid);
 COMMIT;
 SELECT v_transacao AS id_transacao, 'CONCLUIDA' AS status;
END//
DELIMITER ;
