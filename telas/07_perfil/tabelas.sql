-- 07_perfil | consulta de perfil
-- MariaDB 11.4. Executar na ordem numerica, apos criar banco_integrador.
-- Nao executar sobre tabelas existentes sem verificar compatibilidade.
USE banco_integrador;

-- Perfil usa dados ja existentes; nao duplica cadastro.
SELECT c.id_cliente,c.nome_completo,c.email,c.telefone,c.status,u.login
FROM clientes c LEFT JOIN usuarios u ON u.id_cliente=c.id_cliente
WHERE c.id_cliente = 1; -- substituir pelo ID autenticado no backend
