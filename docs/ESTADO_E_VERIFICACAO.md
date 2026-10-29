# Estado e verificação do banco de dados

Atualizado em 28/10/2026. Registro do que foi versionado e das validações realizadas no laboratório.

## Arquivos existentes

- `sql/01_estrutura_banco.sql`: 11 tabelas InnoDB: `clientes`, `usuarios`, `contas`, `saldos`, `transacoes`, `transferencias`, `chaves_pix`, `pix_transferencias`, `pagamentos`, `sessoes` e `logs_auditoria`.
- `sql/02_procedimentos.sql`: procedures `sp_transferir` e `sp_transferir_pix` para operações atômicas simuladas; instaladas e testadas no container de testes.
- `sql/03_verificacao_banco.sql`: consultas de verificação.
- `sql/04_clientes_ficticios.sql`: 10 clientes fictícios de laboratório.
- `sql/05_contas_saldos_ficticios.sql`: 10 contas correntes, agência 0001, com saldos iniciais de R$ 0,00.
- `telas/`: scripts organizados por funcionalidade do frontend.
- `compose.yaml`: configuração original do container `banco_integrador`. O container local `banco_integrador_teste` pode ter configuração diferente e não está representado neste compose.

## O que foi validado no laboratório

- Estrutura de 11 tabelas e 14 relacionamentos por chave estrangeira.
- Inserção e consulta de 10 clientes fictícios.
- Consulta de 10 contas e 10 saldos zerados.
- Acesso ao MariaDB 11.4 pelo container `banco_integrador_teste`.
- O erro `ERROR 1046 (3D000): No database selected` é resolvido executando `USE banco_integrador;` antes das consultas.

Estas verificações foram realizadas durante o desenvolvimento; **não garantem o estado atual** do banco local. No teste relatado: 0 usuários, 1 chave PIX fictícia ativa, 1 transferência comum concluída, 1 PIX concluído e 0 pagamentos. O estado atual deve ser consultado no container.

## Consultas somente leitura para verificar o ambiente

Conecte-se ao container de teste existente:

```bash
docker ps -a
docker start banco_integrador_teste
docker exec -it banco_integrador_teste mariadb -u root -p
```

Dentro do MariaDB:

```sql
SHOW DATABASES;
USE banco_integrador;
SHOW TABLES;

SELECT 'clientes' AS tabela, COUNT(*) AS total FROM clientes
UNION ALL SELECT 'usuarios', COUNT(*) FROM usuarios
UNION ALL SELECT 'contas', COUNT(*) FROM contas
UNION ALL SELECT 'saldos', COUNT(*) FROM saldos
UNION ALL SELECT 'transacoes', COUNT(*) FROM transacoes
UNION ALL SELECT 'transferencias', COUNT(*) FROM transferencias
UNION ALL SELECT 'chaves_pix', COUNT(*) FROM chaves_pix
UNION ALL SELECT 'pix_transferencias', COUNT(*) FROM pix_transferencias
UNION ALL SELECT 'pagamentos', COUNT(*) FROM pagamentos
UNION ALL SELECT 'sessoes', COUNT(*) FROM sessoes
UNION ALL SELECT 'logs_auditoria', COUNT(*) FROM logs_auditoria;

SELECT c.nome_completo, a.agencia, a.numero_conta, a.tipo_conta,
       a.status, s.saldo_disponivel
FROM clientes c
JOIN contas a ON a.id_cliente = c.id_cliente
JOIN saldos s ON s.id_conta = a.id_conta
ORDER BY a.numero_conta;

SELECT TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
FROM information_schema.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = 'banco_integrador'
  AND REFERENCED_TABLE_NAME IS NOT NULL;

SHOW PROCEDURE STATUS WHERE Db = 'banco_integrador';
```

Para ver a estrutura completa de uma tabela: `SHOW CREATE TABLE clientes\G`. Para consultar campos e tipos: `DESCRIBE usuarios;`.

## Cuidados

- **Não executar** `docker compose down -v`, `docker system prune --volumes` nem apagar containers ou volumes existentes.
- Não executar novamente o esquema em um banco com dados sem backup e revisão.
- Não publicar senhas, tokens, arquivos `.env` ou dados pessoais reais.
- Os e-mails fictícios `@gmail.com` podem coincidir com contas reais: não enviar mensagens.
- O repositório contém scripts e documentação, **não** o conteúdo persistente dos volumes Docker.

## Próximos passos

O backend será refeito em Python/FastAPI usando este MariaDB como fonte única de dados: conexão e healthcheck; cadastro; autenticação Argon2id; perfil, conta e dashboard; transferências ACID; PIX e pagamentos simulados; segurança e testes. Existe um esqueleto inicial em `backend/`, ainda sem integração completa.

## Evidências dos testes manuais de 28/10/2026 (somente banco_integrador_teste)

- Containers identificados: `banco_integrador_teste` em 127.0.0.1:3307 e `banco_integrador` em 127.0.0.1:3306. Todos os testes financeiros descritos foram realizados no de testes.
- 10 clientes, 10 contas e 10 saldos; nenhum usuário cadastrado. As senhas serão geradas e verificadas pelo backend, usando hash adequado (ex.: Argon2id).
- Saldo fictício inicial preparado: conta 1 (Ana) R$ 1.000,00; conta 2 (Bruno) R$ 0,00.
- `CALL sp_transferir(1,2,200.00,'TESTE-TRANSFERENCIA-001')`: concluída, ID de transação 1. Saldos: R$ 800,00 e R$ 200,00.
- Transferência de R$ 1.500,00: erro `Saldo insuficiente`, sem alteração de saldo nem registro indevido.
- Repetição da chave `TESTE-TRANSFERENCIA-001`: erro 1062, sem novo débito, apenas uma transação com essa chave.
- Integridade: soma dos dois saldos R$ 1.000,00; nenhuma conta sem saldo; nenhuma transferência sem transação.
- Chave PIX fictícia `pix-teste-bruno-001` (tipo ALEATORIA, conta 2) cadastrada; duplicação rejeitada com erro 1062.
- `CALL sp_transferir_pix(1,'pix-teste-bruno-001',100.00,'TESTE-PIX-001','TXID-PIX-001')`: concluída, transação 3; saldos R$ 700,00 e R$ 300,00; registro em `pix_transferencias` conferido.
- PIX de R$ 1.500,00: erro `Saldo insuficiente`, sem alterar saldos nem criar transação.
- **Ainda pendentes:** testes de PIX duplicado por idempotency_key e txid, concorrência, pagamento, backup/restauração, autenticação e permissões.
- A chave `pix-teste-bruno-001` não é uma chave válida para o PIX real. Este laboratório não executa transferências externas.
- Os registros de teste e saldos vivem no volume local do Docker: **não** foram exportados para o GitHub. Os scripts do repositório também **não** são aplicados automaticamente no MariaDB.
