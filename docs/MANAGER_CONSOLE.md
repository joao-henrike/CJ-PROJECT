# CJ Bank — Console de gerência (laboratório)

Este é um sistema didático e não equivale à operação regulada de um banco.

## Escopo e segregação

- Manager: procurar conta por número **exato** com protocolo/motivo, obter somente número da conta, nome mascarado, estado e data de abertura; realizar bloqueio preventivo; solicitar desbloqueio para revisão.
- Supervisor: mesmos direitos do manager, mais fila de liberação de contas bloqueadas, decisão sobre solicitações feitas por outro funcionário e visualização dos últimos 30 eventos administrativos.
- Cliente comum: nenhuma rota administrativa habilitada. Não há conta admin default nem papel concedido na criação de clientes.
- Nenhum funcionário tem listagem de clientes, pesquisa livre por CPF/nome, saldo, extrato, histórico de transações, acesso a credenciais ou alteração direta de saldo, cartão, Pix e cadastro.
- Não existe endpoint no painel para atribuir papel privilegiado. Atribuição e revogação são exclusivamente via shell do operador do ambiente.

## Controles técnicos

Todos os endpoints validam token JWT ligado a sessão existente e não revogada, função ativa em staff_roles consultada no MariaDB, MFA TOTP habilitado e step-up com duração de 10 minutos. O protocolo possui 5–32 caracteres maiúsculos, dígitos e hífen. Motivos são selecionados numa lista fixa e o número de conta precisa ser exato.

Toda consulta autorizada é auditada, inclusive conta não encontrada, sem gravar o número tentado no audit log. A operação de bloqueio/desbloqueio exige consulta anterior da mesma conta por mesmo funcionário/sessão/protocolo/motivo nos últimos 15 minutos. O desbloqueio depende de supervisor **diferente** do solicitante. Acesso revogado e MFA desativado invalidam a próxima chamada.

Não existe função para creditar ou movimentar valores em nome de clientes. Ações são transacionais no banco de dados e a conta bloqueada não participa de transferências bancárias comuns nem agendamentos executados.

## Migração em volumes MariaDB existentes

Faça backup do banco antes de aplicar DDL e preserve alterações locais no Compose. Na raiz do repo:

    sh scripts/migrate-admin.sh

O arquivo db/mariadb/004_staff_admin.sql utiliza CREATE TABLE IF NOT EXISTS e nunca popula papéis automaticamente. Em volumes MariaDB existentes, o diretório de inicialização não é executado outra vez: é necessário rodar a migração manual.

## Conceder e revogar papéis

Crie primeiro duas contas fictícias distintas (preferencialmente de funcionários dedicados, não clientes seed), cada uma com senha forte e MFA configurado na página /perfil.html. A seguir, no host administrativo:

    sh scripts/admin-grant-role.sh usuario_gerente manager
    sh scripts/admin-grant-role.sh usuario_supervisor supervisor

Para retirar o acesso:

    sh scripts/admin-revoke-role.sh usuario_gerente

Não reutilize a mesma identidade como solicitante e aprovador; a API rejeita esse caso. Confira se o comando de concessão retornou uma linha para o usuário; caso contrário, o usuário não existe e nenhum papel foi concedido.

## Deploy e validação

Após a migração, e já na branch gerencial:

    node scripts/test-admin-console.cjs
    node --check apps/frontend/public/assets/js/admin.js

    sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build --no-deps --force-recreate accounts-api frontend firewall

Acesse http://127.0.0.1:8080/admin.html pelo browser local.

Testes mínimos: usuário comum não entra (403); gerente sem step-up MFA não consulta (428); conta inexiste retorna 404; protocolo incorreto gera 400; bloqueio com consulta prévia válida funciona; tentativa de desbloqueio não muda estado da conta; supervisor diferente aprova; autor da solicitação não pode decidir; conta sem role autorizada nunca vê dados de outras contas; MFA desabilitado ou papel revogado corta o acesso.

## Limitações antes de uso real

O protocolo é apenas uma referência interna e não é validado com sistema externo de tickets. Não há SSO corporativo, IAM de funcionários independente do usuário bancário, validação KYC/AML, quatro olhos fora da aplicação, trilha imutável de eventos nem requisitos de produção regulada. A senha e o TOTP usados são os mecanismos da plataforma acadêmica. Não introduza dados reais de clientes e faça revisão independente de segurança antes de qualquer aplicação real.
