# Projeto Integrador — Banco de Dados (MariaDB)

Esta branch reúne a documentação do banco de dados do sistema bancário simulado e os dashboards de monitoramento desenvolvidos para o Banco Aurora. As pastas em `telas/` documentam as tabelas e consultas relacionadas às telas do frontend.

## 1. Encontre a tela e suas tabelas

| Tela do frontend | Pasta SQL | Tabelas utilizadas | Para que serve |
|---|---|---|---|
| cadastro.html | [01_cadastro](telas/01_cadastro/tabelas.sql) | `clientes` | Dados cadastrais |
| login.html | [02_login](telas/02_login/tabelas.sql) | `usuarios`, `sessoes` | Login, hash de senha, sessões |
| conta.html | [03_conta](telas/03_conta/tabelas.sql) | `contas`, `saldos` | Agência, conta e saldo |
| transferencias.html | [04_transferencias](telas/04_transferencias/tabelas.sql) | `transacoes`, `transferencias` | Histórico e transferências |
| pix.html | [05_pix](telas/05_pix/tabelas.sql) | `chaves_pix`, `pix_transferencias` | Chaves e registros PIX |
| pagamentos.html | [06_pagamentos](telas/06_pagamentos/tabelas.sql) | `pagamentos` + `transacoes` | Registro de pagamentos |
| perfil.html | [07_perfil](telas/07_perfil/tabelas.sql) | Consulta `clientes` + `usuarios` | Dados do perfil, sem duplicar tabela |
| dashboard.html | [08_dashboard](telas/08_dashboard/tabelas.sql) | Consulta `contas`, `saldos`, `transacoes` | Resumo e movimentações |
| Segurança (interna) | [09_seguranca](telas/09_seguranca/tabelas.sql) | `logs_auditoria` | Registro de eventos |

**São 11 tabelas ao todo.** As pastas de Perfil e Dashboard contêm consultas `SELECT`, pois essas telas reutilizam dados existentes. `transacoes` é compartilhada por transferências, PIX e pagamentos; não deve ser recriada em cada tela.

## 2. Estrutura do repositório

```text
Projeto-Integrador-Banco-de-dados/
├── README.md                  ← Você está aqui
├── compose.yaml               ← Container MariaDB 11.4
├── .env.example               ← Exemplo de configuração, sem segredos
├── .gitignore                 ← Proteção de credenciais e backups
├── telas/
│   ├── 01_cadastro/tabelas.sql
│   ├── 02_login/tabelas.sql
│   ├── 03_conta/tabelas.sql
│   ├── 04_transferencias/tabelas.sql
│   ├── 05_pix/tabelas.sql
│   ├── 06_pagamentos/tabelas.sql
│   ├── 07_perfil/tabelas.sql
│   ├── 08_dashboard/tabelas.sql
│   └── 09_seguranca/tabelas.sql
└── sql/
    ├── 01_estrutura_banco.sql ← Instala todas as 11 tabelas de uma vez
    ├── 02_procedimentos.sql  ← Transferências interna e PIX simuladas
    ├── 03_verificacao_banco.sql ← Confere o banco
    ├── 04_clientes_ficticios.sql ← 10 clientes de teste
    └── 05_contas_saldos_ficticios.sql ← 10 contas e saldos de teste
```

## 3. Como usar no laboratório (Kali Linux)

**Antes de tudo:** se você já tem tabelas ou dados no MariaDB, faça backup e compare as estruturas. Este esquema foi projetado para **banco novo**. Não execute a instalação sobre o banco existente sem revisão.

Para criar um laboratório novo:

```bash
git clone https://github.com/Alissonbrsp/Projeto-Integrador-Banco-de-dados.git
cd Projeto-Integrador-Banco-de-dados
cp .env.example .env
nano .env
docker compose up -d
docker compose ps
```

Defina senhas fortes e diferentes no `.env`. O banco fica acessível somente em `127.0.0.1:3306` no host.

**Escolha apenas UMA forma de criar as tabelas:**

**Opção A — mais simples:** execute o arquivo `sql/01_estrutura_banco.sql` uma única vez. Ele cria todas as tabelas na ordem correta.

**Opção B — didática:** execute os arquivos `telas/01_cadastro` até `telas/06_pagamentos` e depois `telas/09_seguranca`, **nessa ordem**. As pastas 07 e 08 são consultas, não criam tabelas. Primeiro crie o banco com `CREATE DATABASE banco_integrador;`.

Para executar a **Opção A**, copie os arquivos ao container:

```bash
docker cp sql/01_estrutura_banco.sql banco_integrador:/tmp/01_estrutura_banco.sql
docker cp sql/02_procedimentos.sql banco_integrador:/tmp/02_procedimentos.sql
docker cp sql/03_verificacao_banco.sql banco_integrador:/tmp/03_verificacao_banco.sql
docker exec -it banco_integrador mariadb -u root -p
```

Dentro do MariaDB:

```sql
SOURCE /tmp/01_estrutura_banco.sql;
SOURCE /tmp/02_procedimentos.sql;
SOURCE /tmp/03_verificacao_banco.sql;
```

## 4. Como conferir

```sql
USE banco_integrador;
SHOW TABLES;
SELECT COUNT(*) AS total_clientes FROM clientes;
SELECT COUNT(*) AS total_contas FROM contas;
```

Para popular um **banco de teste vazio**, após criar as tabelas, execute `sql/04_clientes_ficticios.sql` e depois `sql/05_contas_saldos_ficticios.sql`. Os scripts criam 10 clientes fictícios, 10 contas correntes e 10 saldos iniciais zerados. Não rode scripts de instalação em um banco existente sem backup e revisão. Os e-mails ilustrativos podem coincidir com endereços reais; não envie mensagens para eles.

Para conferir o ambiente de testes existente e consultar os dados sem modificá-los, veja [docs/ESTADO_E_VERIFICACAO.md](docs/ESTADO_E_VERIFICACAO.md).

## 5. Segurança e responsabilidades

- **Banco de dados:** armazena dados e garante integridade por chaves estrangeiras e transações ACID.
- **Backend:** valida permissões, autentica usuários, gera hashes de senha (Argon2id/bcrypt), implementa regras de negócio e chama o banco.
- **Frontend:** mostra telas e envia solicitações à API; não deve conectar diretamente ao MariaDB.
- **Transferência interna:** `sql/02_procedimentos.sql` implementa débito e crédito atômicos. Precisa de contas e saldos de teste previamente criados.
- **PIX:** a procedure `sp_transferir_pix` simula movimentações entre contas internas, sem integração com o SPI/Banco Central. **Pagamentos:** a tabela existe, mas a rotina de débito ainda não foi implementada.
- Nunca publique `.env`, senhas, dados reais de clientes ou backups. Este é um projeto **educacional**, não pronto para produção bancária.

## 6. Próximos passos do projeto

O frontend possui telas de cadastro, login, dashboard, conta, perfil, transferências, PIX e pagamentos. A equipe decidiu planejar um **novo backend Python/FastAPI integrado ao MariaDB**. Há um esqueleto inicial de backend em `backend/`; autenticação e fluxos financeiros ainda não foram integrados. Plano de trabalho:

1. Estrutura FastAPI, configuração segura e conexão com MariaDB.
2. Cadastro de clientes e criação transacional de conta/saldo.
3. Usuários, hash Argon2id, login, sessões e autorização.
4. Consultas de perfil, conta, saldo e dashboard.
5. Transferências atômicas, idempotência e auditoria.
6. PIX simulado e pagamentos simulados.
7. Segurança, Docker, testes automatizados e integração com frontend.

**Status de execução:** os scripts de estrutura e dados fictícios foram executados e conferidos no ambiente de testes durante o desenvolvimento, mas o estado atual do container deve ser verificado localmente. No container de teste, `sp_transferir` e `sp_transferir_pix` foram instaladas e tiveram cenários básicos validados. O banco local não é sincronizado automaticamente com o GitHub; consulte a documentação de testes para evidências e limitações.

## 7. Monitoramento — Banco Aurora

Foram organizados três dashboards JSON para importação no **Grafana**, utilizando as métricas do **Prometheus** e, na Central de Incidentes, os logs do **Loki**:

- [Transações Bancárias](Monitoramento/Transacoes-Bancarias/transacoes-bancarias.json): acompanhamento de transferências, pagamentos, falhas e taxa de sucesso.
- [Disponibilidade dos Serviços](Monitoramento/Disponibilidade-dos-Servicos/disponibilidade-servicos.json): disponibilidade, desempenho e indicadores dos serviços.
- [Central de Segurança e Incidentes](Monitoramento/Central-de-Seguranca-e-Incidentes/central-seguranca-incidentes.json): alertas ativos, falhas de autenticação, indisponibilidades, erros críticos, eventos suspeitos e linha temporal.

**Uso:** importe os arquivos `.json` em **Grafana → Dashboards → New → Import**. Os painéis dependem de métricas e logs coletados no ambiente; a exibição de incidentes simulados precisa ser validada após os testes. Uma proposta visual **SOC v2** foi preparada separadamente para avaliação e ainda não substitui o dashboard versionado.
