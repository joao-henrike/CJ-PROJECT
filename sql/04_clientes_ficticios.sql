-- Dados exclusivamente ficticios para testes do Projeto Integrador.
-- CPFs e telefones sao identificadores simulados; nao usar como dados reais.
-- E-mails ilustrativos podem coincidir com caixas reais; nao enviar mensagens.
-- Executar somente no container banco_integrador_teste.
USE banco_integrador;

INSERT INTO clientes (nome_completo, cpf, data_nascimento, email, telefone, status)
VALUES
('Ana Beatriz Oliveira', '90000000001', '1998-04-12', 'ana.oliveira@gmail.com', '11980001001', 'ATIVO'),
('Bruno Henrique Martins', '90000000002', '1995-09-23', 'bruno.martins@gmail.com', '11980001002', 'ATIVO'),
('Camila Rodrigues Souza', '90000000003', '2001-01-17', 'camila.souza@gmail.com', '11980001003', 'ATIVO'),
('Daniel Ferreira Lima', '90000000004', '1992-06-08', 'daniel.lima@gmail.com', '11980001004', 'ATIVO'),
('Eduarda Costa Ribeiro', '90000000005', '1999-11-30', 'eduarda.ribeiro@gmail.com', '11980001005', 'ATIVO'),
('Felipe Almeida Rocha', '90000000006', '1996-03-21', 'felipe.rocha@gmail.com', '11980001006', 'ATIVO'),
('Gabriela Mendes Carvalho', '90000000007', '2000-08-14', 'gabriela.carvalho@gmail.com', '11980001007', 'ATIVO'),
('Henrique Barbosa Nunes', '90000000008', '1994-12-05', 'henrique.nunes@gmail.com', '11980001008', 'ATIVO'),
('Isabela Pereira Gomes', '90000000009', '1997-07-19', 'isabela.gomes@gmail.com', '11980001009', 'ATIVO'),
('Lucas Araujo Teixeira', '90000000010', '2002-02-26', 'lucas.teixeira@gmail.com', '11980001010', 'ATIVO')
ON DUPLICATE KEY UPDATE email = VALUES(email);

SELECT id_cliente, nome_completo, cpf, data_nascimento, email, telefone, status
FROM clientes
WHERE cpf BETWEEN '90000000001' AND '90000000010'
ORDER BY id_cliente;
