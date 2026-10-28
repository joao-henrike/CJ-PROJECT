-- Consultas de verificacao sem alterar dados
USE banco_integrador;
SHOW TABLES;
SELECT table_name, engine FROM information_schema.tables
 WHERE table_schema = 'banco_integrador' ORDER BY table_name;
SELECT COUNT(*) AS total_clientes FROM clientes;
SELECT COUNT(*) AS total_contas FROM contas;
SELECT COUNT(*) AS total_transacoes FROM transacoes;
SELECT routine_name FROM information_schema.routines
 WHERE routine_schema = 'banco_integrador' AND routine_type = 'PROCEDURE';
-- Inspecione relacoes:
SELECT table_name, constraint_name, referenced_table_name
 FROM information_schema.key_column_usage
 WHERE table_schema='banco_integrador' AND referenced_table_name IS NOT NULL
 ORDER BY table_name, constraint_name;
