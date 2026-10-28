-- 08_dashboard | consultas do painel
-- MariaDB 11.4. Executar na ordem numerica, apos criar banco_integrador.
-- Nao executar sobre tabelas existentes sem verificar compatibilidade.
USE banco_integrador;

-- Consultas de leitura; a aplicacao deve filtrar pelo cliente autenticado.
SELECT c.id_conta,c.agencia,c.numero_conta,c.tipo_conta,COALESCE(s.saldo_disponivel,0) AS saldo
FROM contas c LEFT JOIN saldos s ON s.id_conta=c.id_conta
WHERE c.id_cliente=1; -- exemplo: trocar pelo ID do usuario autenticado

SELECT t.id_transacao,t.tipo,t.valor,t.status,t.criada_em
FROM transacoes t JOIN contas c ON c.id_conta=t.id_conta_origem OR c.id_conta=t.id_conta_destino
WHERE c.id_cliente=1 ORDER BY t.criada_em DESC LIMIT 10;
