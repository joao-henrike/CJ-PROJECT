-- Consulta segura para verificar clientes e situacao do login.
-- Usuarios/senhas ainda nao foram criados: cadastro deve ser realizado pelo backend.
-- Somente leitura. Nao inserir senha em texto puro nem hashes inventados.
USE banco_integrador;
SELECT c.id_cliente, c.nome_completo, c.email,
       CASE WHEN u.id_usuario IS NULL THEN 'SEM_LOGIN'
            ELSE 'LOGIN_CADASTRADO' END AS situacao_login,
       u.login, u.status AS status_usuario
FROM clientes c
LEFT JOIN usuarios u ON u.id_cliente = c.id_cliente
WHERE c.cpf BETWEEN '90000000001' AND '90000000010'
ORDER BY c.id_cliente;
