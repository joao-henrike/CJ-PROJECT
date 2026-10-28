-- Projeto Integrador: contas e saldos de teste para os 10 clientes ficticios.
-- Executar APOS sql/01_estrutura_banco.sql e sql/04_clientes_ficticios.sql.
-- Nao altera o container antigo. Nao executa transferencias.
USE banco_integrador;

START TRANSACTION;

INSERT INTO contas (id_cliente, agencia, numero_conta, tipo_conta, status)
SELECT c.id_cliente, '0001',
       CONCAT('100', LPAD(SUBSTRING(c.cpf, -2), 2, '0')),
       'CORRENTE', 'ATIVA'
FROM clientes c
WHERE c.cpf BETWEEN '90000000001' AND '90000000010'
  AND NOT EXISTS (
    SELECT 1 FROM contas x
    WHERE x.agencia = '0001'
      AND x.numero_conta = CONCAT('100', LPAD(SUBSTRING(c.cpf, -2), 2, '0'))
  );

INSERT INTO saldos (id_conta, saldo_disponivel)
SELECT a.id_conta, 0.00
FROM contas a
JOIN clientes c ON c.id_cliente = a.id_cliente
WHERE c.cpf BETWEEN '90000000001' AND '90000000010'
  AND a.agencia = '0001'
  AND a.numero_conta = CONCAT('100', LPAD(SUBSTRING(c.cpf, -2), 2, '0'))
  AND NOT EXISTS (SELECT 1 FROM saldos s WHERE s.id_conta = a.id_conta);

COMMIT;

SELECT c.nome_completo, a.agencia, a.numero_conta, a.tipo_conta,
       a.status, s.saldo_disponivel
FROM clientes c
JOIN contas a ON a.id_cliente = c.id_cliente
JOIN saldos s ON s.id_conta = a.id_conta
WHERE c.cpf BETWEEN '90000000001' AND '90000000010'
  AND a.agencia = '0001'
ORDER BY a.numero_conta;
