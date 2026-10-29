# Importação JSON — dados fictícios

Este diretório substitui a cópia anterior dos scripts SQL. Contém **10 clientes fictícios**, **10 contas com saldo inicial zero** e um arquivo `usuarios.json` vazio, porque **nenhum usuário/senha foi criado**. O backend FastAPI deverá criar o login e o hash de senha; não importe senhas em texto puro.

**MariaDB não importa automaticamente um JSON arbitrário para várias tabelas relacionais.** O arquivo `importar_json.py` lê os JSONs e insere clientes, contas e saldos respeitando as chaves estrangeiras.

## Importação (somente ambiente de testes)

1. Certifique-se de que as 11 tabelas já existem no banco `banco_integrador` e que a porta 3307 corresponde ao container `banco_integrador_teste`.
2. Instale a dependência em ambiente virtual: `pip install mariadb` (no Kali/Debian pode exigir `libmariadb-dev`).
3. No diretório desta pasta, defina a senha local sem publicá-la: `read -rs DB_PASSWORD; export DB_PASSWORD; echo`.
4. Execute: `python3 importar_json.py --confirmar-teste`.
5. Depois: `unset DB_PASSWORD`.

O importador se conecta exclusivamente a `127.0.0.1:3307`, com `DB_USER=root` por padrão; aceita `DB_USER` alternativo. Não cria esquema, não exclui dados e não sobrescreve saldos existentes. Se encontrar conflito de CPF/nome ou conta de outro cliente, interrompe e desfaz a operação. **Não** importa transações, PIX ou registros reais do volume Docker.

Arquivos:
- `clientes.json`: dados fictícios cadastrais.
- `contas.json`: vínculo com clientes pelo CPF fictício e saldo inicial.
- `usuarios.json`: lista vazia; login será criado pelo backend.
- `importar_json.py`: importação transacional.

**Atenção:** os e-mails ilustrativos `@gmail.com` podem coincidir com endereços reais. Não envie mensagens a eles. Execute somente em ambiente de laboratório e faça backup antes de qualquer importação. Os scripts originais em `sql/` foram preservados.
