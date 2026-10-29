# Dados fictícios de teste — Projeto Integrador

Esta pasta reúne os scripts já existentes no projeto para **10 clientes fictícios e suas contas**, e a consulta do estado de login. Os originais continuam na pasta `sql/`; esta é uma cópia organizada para facilitar a integração.

## Conteúdo
- `01_clientes_ficticios.sql`: cadastro dos 10 clientes simulados.
- `02_contas_saldos_ficticios.sql`: contas correntes e saldos iniciais em zero.
- `03_verificar_login.sql`: consulta clientes e seus usuários por LEFT JOIN, sem criar senhas.
- `04_estrutura_login.sql`: referência das tabelas `usuarios` e `sessoes` (não executar sobre banco existente sem revisão).

## Estado confirmado nos testes
- 10 clientes, 10 contas, 10 saldos; **0 usuários cadastrados**.
- A criação de login, hash de senha e sessão será feita no backend FastAPI. **Nenhuma senha foi criada ou publicada**.
- Ana (conta ID 1) e Bruno (ID 2) participaram de testes controlados: saldo final observado R$ 700,00 e R$ 300,00, respectivamente. Esses saldos **não são** os saldos iniciais gerados pelo script.
- Os dados e transações efetivamente armazenados no volume Docker **não são exportados** por esta pasta.

## Como usar
Execute os scripts de criação de dados **somente em um banco de testes novo**, depois de criar as 11 tabelas com `sql/01_estrutura_banco.sql`. Os scripts usam dados ilustrativos, mas alguns endereços de e-mail podem corresponder a caixas reais: não envie mensagens a eles.

Não execute novamente a instalação no banco principal nem rode scripts sem backup/revisão. Para apenas consultar o login, execute `03_verificar_login.sql`. A estrutura de autenticação em `04_estrutura_login.sql` é somente referência e não deve ser reaplicada a um banco existente.

A procedure PIX está em `sql/02_procedimentos.sql`, não nesta pasta.
