# Backend — Banco Aurora (Python)

> Manual técnico consolidado preservado. Para configuração atual de pools, réplicas, filas e PQC consulte [escalabilidade](../escalabilidade/README.md) e [PQC](../seguranca/criptografia-pos-quantica.md).
> **Backend e contratos preservados. Atualização documental 14/11/2026:** entrada externa preferida do laboratório web é `https://cjbank.com` em 127.0.0.1:443 via TLS-edge → firewall:8082 → gateway; os comandos HTTP 8080 abaixo aplicam-se ao **modo Compose base sem HTTPS**. Consulte [guia HTTPS](../HTTPS_LOCAL_CJBANK.md).

Documentação técnica e operacional do backend do **Banco Aurora**, uma aplicação bancária **fictícia para laboratório acadêmico**. O backend atende autenticação, cadastro, contas, extrato, transferências, chaves Pix simuladas e pagamento de contas. Ele usa FastAPI e MariaDB e é executado em serviços isolados por contêiner.

> **Limite de uso:** este projeto é uma demonstração acadêmica. Contas, CPFs, e-mails e operações de seed são fictícios. Não use dados pessoais reais, credenciais de produção nem dinheiro real. As rotas Pix não se conectam ao SPI/DICT do Banco Central.

## 1. Escopo e componentes

O backend tem três serviços HTTP independentes e uma biblioteca compartilhada:

| Componente | Responsabilidade | Acesso ao MariaDB | Valida JWT |
|---|---|---:|---:|
| **auth-service** | Login, cadastro local, emissão de JWT e login opcional com Google OAuth | Sim | Emite tokens |
| **accounts-api** | Perfil, saldo, extrato, comprovantes, consulta de destinatário, transferências, Pix, cartões demonstrativos, MFA, sessões, histórico de acesso e agendamentos | Sim | Sim |
| **payments-service** | Endpoint de pagamento de contas; encaminha a operação para o ledger do accounts-api | Não | Não; repassa o JWT do cliente |
| **aurora_common** | Configuração, JWT, pool de banco, middlewares, erros HTTP, logs JSON, métricas e utilitários compartilhados | Fornece a camada comum | Implementa emissão/verificação |
| **aurora_testing** | Helpers usados nos testes — dados, tokens e métricas de teste | Não é biblioteca de runtime | Uso exclusivo em testes |

A implementação Python substituiu os serviços Node/Express anteriores preservando os contratos de HTTP, os nomes de métricas e o formato de logs importantes para o frontend e para a stack de observabilidade. O contexto da migração está em [docs/backend-python-migration.md](../backend-python-migration.md).

## 2. Arquitetura e fluxo de requisições

Em execução pelo **Compose base**, o tráfego passa pela borda HTTP e pelo gateway Nginx. **Com overlays HTTPS ativos**, entra primeiro em `tls-edge` na porta HTTPS 443 local e segue para `firewall:8082` via HTTP privado. Os serviços de aplicação não publicam suas portas diretamente no host.

    Navegador / cliente
        |
        v
    Firewall HTTP (127.0.0.1:8080)
        |
        v
    Gateway Nginx interno
        |-- /api/auth/*      -> auth-service:3000
        |-- /api/accounts/*  -> accounts-api:3000
        |-- /api/pix/*       -> accounts-api:3000 (/pix/*)
        |-- /api/payments/*  -> payments-service:3000
        +-- demais caminhos  -> frontend

O firewall e o gateway têm responsabilidades próprias; consulte [apps/firewall/README.md](../../apps/firewall/README.md) e [apps/gateway/nginx.conf](../../apps/gateway/nginx.conf) para regras de borda, limites, prefixos e balanceamento.

### Comunicação interna

- **auth-service → MariaDB:** consulta credenciais e cria titular, usuário, conta e chave CPF inicial quando aplicável.
- **accounts-api → MariaDB:** é o dono das operações de saldo, transações e chaves Pix. Transferências e pagamentos compartilham o mesmo ledger.
- **payments-service → accounts-api:** envia a requisição de transferência para a conta de sistema **BILLERS-0**, preservando o cabeçalho **Authorization** e encaminhando, quando presentes, **Idempotency-Key** e o cabeçalho **X-Transaction-TOTP** para a Accounts API.
- **Google OAuth:** quando configurado, auth-service troca o authorization code com o Google e valida o ID token. O restante do login/cadastro continua funcionando sem OAuth Google.

### Camadas internas por serviço

    routes.py -> services.py -> ports.py <- repositories.py
       HTTP       regras de      contratos     SQL / driver

- **routes.py:** transforma HTTP em comando de serviço e produz o status/JSON/redirect esperado.
- **services.py:** implementa os casos de uso e as regras de negócio sem acoplar a lógica ao FastAPI nem ao driver MariaDB.
- **ports.py:** define os contratos/protocolos das dependências.
- **repositories.py:** implementa os contratos com SQL parametrizado; não concatena dados do cliente dentro das consultas.
- **domain.py, payloads.py, params.py, presenters.py e models.py:** concentram validação, regras puras, parsing, modelos internos e representação JSON.
- **main.py:** monta a aplicação, o registry de métricas, as dependências e o ciclo de vida.
- **__main__.py:** ponto de entrada do serviço pelo runtime compartilhado.

Os serviços não são publicados como pacotes Python instaláveis: os Dockerfiles copiam o código-fonte, configuram **PYTHONPATH** e iniciam um processo Uvicorn por contêiner. A escala é feita por réplicas.

## 3. Estrutura do código

    apps/backend/
    ├── README.md
    ├── pyproject.toml                 # configuração comum de Ruff e mypy
    ├── requirements-test.txt          # dependências da suíte
    ├── run-tests.sh                   # executa testes por componente
    ├── Dockerfile.test                # imagem de teste
    ├── .dockerignore
    ├── common/
    │   ├── aurora_common/
    │   │   ├── asgi.py                # métricas HTTP, limite do corpo, labels de rota
    │   │   ├── auth.py                # dependência de autenticação das rotas protegidas
    │   │   ├── db.py                  # pool assíncrono asyncmy
    │   │   ├── dbcheck.py             # ping e espera pela disponibilidade do DB
    │   │   ├── durations.py           # parser de durações
    │   │   ├── errors.py              # erros de aplicação e tradução para HTTP
    │   │   ├── jsonlog.py             # logs estruturados JSON
    │   │   ├── metrics.py             # registry e métricas HTTP Prometheus
    │   │   ├── netutil.py             # utilitários de rede/JSON
    │   │   ├── runtime.py             # carregamento de configuração e Uvicorn
    │   │   ├── security.py            # emissão e verificação de JWT
    │   │   ├── settings.py            # configuração tipada por ambiente
    │   │   ├── timefmt.py             # timestamps compatíveis com o contrato anterior
    │   │   ├── validation.py          # validação de números e valores BIGINT
    │   │   └── web.py                 # criação comum de apps, erros, /metrics
    │   ├── aurora_testing/            # utilitários exclusivos de testes
    │   └── tests/                     # testes da biblioteca comum
    ├── auth-service/
    │   ├── Dockerfile
    │   ├── requirements.txt
    │   ├── requirements-dev.txt
    │   ├── auth_service/
    │   │   ├── domain.py              # CPF e número da conta
    │   │   ├── errors.py
    │   │   ├── google_client.py       # cliente HTTP Google OAuth
    │   │   ├── google_oauth.py        # URL, state e validação de ID token
    │   │   ├── main.py
    │   │   ├── metrics.py
    │   │   ├── models.py
    │   │   ├── passwords.py           # bcrypt
    │   │   ├── payloads.py
    │   │   ├── ports.py
    │   │   ├── repositories.py        # MariaDB
    │   │   ├── routes.py
    │   │   ├── services.py
    │   │   └── settings.py
    │   └── tests/{unit,integration}/
    ├── accounts-api/
    │   ├── Dockerfile
    │   ├── requirements.txt
    │   ├── requirements-dev.txt
    │   ├── accounts_api/
    │   │   ├── domain.py              # titular, classificação e identificadores Pix
    │   │   ├── main.py
    │   │   ├── metrics.py
    │   │   ├── models.py
    │   │   ├── params.py              # paginação, filtro e IDs
    │   │   ├── payloads.py            # transferência
    │   │   ├── pix.py                 # casos de uso Pix
    │   │   ├── ports.py
    │   │   ├── presenters.py          # modelos -> JSON de API
    │   │   ├── repositories.py        # MariaDB e transações
    │   │   ├── routes.py
    │   │   ├── services.py
    │   │   └── settings.py
    │   └── tests/{unit,integration}/
    └── payments-service/
        ├── Dockerfile
        ├── requirements.txt
        ├── requirements-dev.txt
        ├── payments_service/
        │   ├── accounts_client.py     # cliente HTTP do accounts-api
        │   ├── main.py
        │   ├── metrics.py
        │   ├── payloads.py
        │   ├── ports.py
        │   ├── routes.py
        │   ├── services.py
        │   └── settings.py
        └── tests/{unit,integration}/

## 4. Stack e dependências

- **Python 3.12**, base das imagens **python:3.12-slim**.
- **FastAPI 0.162.0**, **Starlette 1.10.0** e **Uvicorn 0.54.0** para HTTP/ASGI; Starlette fica fixado explicitamente para controlar a dependência transitiva corrigida.
- **Pydantic 2.14.2** e **pydantic-settings 2.16.2** para parsing/validação e configuração.
- **asyncmy 0.2.17** para conexões assíncronas e pool de conexões MariaDB.
- **PyJWT 2.15.1** para JWT; o auth-service usa o extra **crypto** para validar ID tokens Google.
- **bcrypt 4.2.1** para senhas locais.
- **httpx 0.28.1** para o cliente OAuth e a chamada interna payments-service → accounts-api.
- **prometheus-client 0.26.0** para métricas.
- **pytest 9.2.0** para testes; as dependências de runtime têm versões fixadas nos **requirements.txt** de cada serviço.

Não há ORM: o acesso ao MariaDB usa SQL explícito nos repositórios. As queries parametrizam dados externos. O backend não inclui um cache/Redis ou fila de mensagens.

## 5. Configuração

### 5.1 Variáveis lidas pelas aplicações

As configurações são validadas na inicialização por Pydantic. Variável vazia é tratada como não definida (**env_ignore_empty=True**). Se a configuração obrigatória estiver ausente ou inválida, o processo escreve evento **startup_error** em JSON e encerra.

| Variável | Serviços | Padrão / regra |
|---|---|---|
| **PORT** | Todos | **3000**; inteiro de 1 a 65535 |
| **LOG_LEVEL** | Todos | **INFO**; valores aceitos: **DEBUG**, **INFO**, **WARNING**, **ERROR**, **CRITICAL** |
| **DB_HOST** | Auth, accounts | **localhost**; no Compose é **db** |
| **DB_PORT** | Auth, accounts | **3306** |
| **DB_USER** | Auth, accounts | Obrigatória; no Compose é **bank_app** |
| **DB_PASSWORD** | Auth, accounts | Obrigatória; no Compose vem de **DB_APP_PASSWORD** |
| **DB_NAME** | Auth, accounts | Obrigatória; no Compose vem de **MARIADB_DATABASE** |
| **JWT_SECRET** | Auth, accounts | Obrigatória; segredo aleatório com pelo menos 32 caracteres, não um placeholder |
| **JWT_EXPIRES_IN** | Auth | **1h**; aceita durações como **30m**, **1h**, **7d** ou número puro em segundos |
| **GOOGLE_CLIENT_ID** | Auth | Opcional; necessário para Google OAuth |
| **GOOGLE_CLIENT_SECRET** | Auth | Opcional e secreto; necessário para Google OAuth |
| **GOOGLE_CALLBACK_URL** | Auth | Opcional; URL de callback registrada no Google |
| **PORTAL_BASE_URL** | Auth | **http://localhost:8080**; base para redirects ao portal |
| **BILLERS_ACCOUNT_NUMBER** | Accounts, payments | **BILLERS-0** |
| **ACCOUNTS_API_URL** | Payments | **http://accounts-api:3000** |
| **ACCOUNTS_API_TIMEOUT_SECONDS** | Payments | **10** segundos; deve ser maior que zero e no máximo 60 |

As três variáveis **GOOGLE_CLIENT_ID**, **GOOGLE_CLIENT_SECRET** e **GOOGLE_CALLBACK_URL** precisam estar preenchidas para habilitar o login Google. Sem elas, o serviço continua podendo fazer login e cadastro locais, mas o fluxo Google não fica operacional. A resposta de health do auth-service inclui **googleOauth** para indicar a configuração reconhecida.

O payments-service **não** recebe **JWT_SECRET** e não consulta o banco: ele encaminha o token do cliente para o accounts-api, que autentica a requisição.

### 5.2 Variáveis de infraestrutura em infra/.env

Estas variáveis são lidas pelo Docker Compose e/ou por outros componentes do projeto — não são todas variáveis Python.

| Variável | Uso |
|---|---|
| **MARIADB_ROOT_PASSWORD** | Senha da conta administrativa `root` no MariaDB |
| **DB_APP_PASSWORD** | Senha do usuário de execução `bank_app` (use `openssl rand -hex 32`) |
| **MARIADB_DATABASE** | Banco criado no primeiro início do volume |
| **DB_APP_PASSWORD** | Senha exclusiva do usuário de execução **bank_app** |
| **JWT_SECRET** | Segredo compartilhado para autenticação entre auth-service e accounts-api |
| **GRAFANA_ADMIN_USER** | Usuário administrador do Grafana |
| **GRAFANA_ADMIN_PASSWORD** | Senha do Grafana |
| **GOOGLE_CLIENT_ID**, **GOOGLE_CLIENT_SECRET**, **GOOGLE_CALLBACK_URL** | Configuração OAuth opcional |
| **PORTAL_BASE_URL** | Base dos redirects do portal |

Gere segredos novos para cada ambiente. Exemplo de geração, sem copiar o resultado para o Git:

    openssl rand -hex 32

As senhas de **MARIADB_ROOT_PASSWORD** e **DB_APP_PASSWORD** devem ser diferentes. O bootstrap exige **DB_APP_PASSWORD** em formato hexadecimal para evitar interpolação insegura em SQL. A aplicação deve usar **bank_app**, e não o superusuário. Não versione **infra/.env**.

### 5.3 Banco e pool

O banco transacional é **MariaDB 11.4**. Auth-service e accounts-api usam pool assíncrono asyncmy com **min_size=1**, **max_size=5**, **connect_timeout=5** e **autocommit=True**. Escritas que exigem atomicidade abrem transação explicitamente. O startup espera pelo banco por até 20 tentativas com intervalo de 2 segundos. O health dos serviços que dependem do banco executa **SELECT 1**.

## 6. Contrato HTTP

As rotas abaixo são expostas pelo gateway através do firewall; em **HTTPS local atual** use **`https://cjbank.com/api/...`**, mantendo exatamente os mesmos caminhos. O endereço **`http://localhost:8080`** aplica-se exclusivamente ao Compose base sem overlay HTTPS. Os prefixos externos são removidos antes da chamada interna:

- O prefixo **/api/auth/** encaminha para auth-service; o gateway remove **/api/auth**.
- O prefixo **/api/accounts/** encaminha para accounts-api; o gateway remove **/api/accounts**.
- O prefixo **/api/pix/** encaminha para accounts-api, reescrevendo o caminho para o prefixo **/pix/**.
- O prefixo **/api/payments/** encaminha para payments-service; o gateway remove **/api/payments**.

As rotas locais de cada processo usam o caminho sem prefixo de gateway. Os exemplos a seguir mostram caminhos externos, exceto quando indicado.

### 6.1 Convenções de resposta

- Respostas de erro seguem o formato JSON **{"error":"mensagem"}**.
- Erros de validação esperados usam 400; falha de autenticação usa 401; operações não autorizadas/não disponíveis podem usar 403 ou 409 conforme o caso; recurso não encontrado usa 404; saldo insuficiente usa 422; erro inesperado usa **500 {"error":"erro interno"}**.
- O backend não publica as páginas interativas **/docs**, **/redoc** nem **/openapi.json**.
- Corpos HTTP têm limite comum de 100 KiB; acima disso a resposta é 413.
- O contrato da API preserva nomes camelCase que o frontend já consome.
- Os valores monetários são inteiros em centavos (**amountCents**, **balanceCents**), nunca ponto flutuante.

### 6.2 Autenticação — auth-service

| Método e rota | Autenticação | Descrição |
|---|---|---|
| **GET /api/auth/health** | Não | Health do serviço e do banco; inclui **googleOauth** |
| **POST /api/auth/login** | Não | Login por username e senha |
| **POST /api/auth/signup** | Não | Cadastro local e criação de conta |
| **GET /api/auth/google** | Não | Inicia o redirecionamento OAuth com o Google |
| **GET /api/auth/google/callback** | Cookie/state OAuth | Finaliza o OAuth e redireciona ao portal |

**Login**

Corpo:

    {
      "username": "cliente1",
      "password": "senha-de-laboratorio"
    }

Resposta 200:

    {
      "token": "<JWT>",
      "customer": {
        "id": 1,
        "fullName": "Cliente Teste Um"
      }
    }

Campos ausentes/vazios retornam 400; credenciais inválidas retornam 401 com mensagem genérica. Um bcrypt também é executado quando o usuário não existe para reduzir diferenças óbvias no tempo de resposta. Senhas locais são armazenadas como hash bcrypt, nunca em texto puro.

**Cadastro**

Corpo mínimo:

    {
      "fullName": "Pessoa de Teste",
      "username": "pessoa_teste",
      "password": "uma-senha-segura",
      "documentId": "11144477735"
    }

**documentId** é opcional; quando informado, deve ser CPF válido, aceitando a máscara e normalizando para dígitos. Regras atuais: senha com no mínimo 8 caracteres; **fullName** até 120 caracteres; **username** até 60; documento até 20 caracteres e CPF válido quando presente. Username ou CPF já utilizado retorna 409. A criação do titular, usuário, conta com saldo zero e chave Pix CPF quando aplicável ocorre na mesma transação.

Resposta 201:

    {
      "token": "<JWT>",
      "customer": {
        "id": 7,
        "fullName": "Pessoa de Teste"
      },
      "account": {
        "accountNumber": "00006-6"
      }
    }

O número da conta vem de uma sequência MariaDB e é formatado com cinco dígitos e um dígito final simples. O exemplo numérico é ilustrativo; o próximo número depende do estado do banco.

**Login com Google OAuth**

O início em **/api/auth/google** responde com redirect 302 para Google e define o cookie **_oauth_state** com **HttpOnly**, **SameSite=Lax**, validade de 5 minutos e **Secure** quando a requisição é HTTPS. O callback compara o **state** da URL com o cookie, valida o state assinado, troca o code e valida o ID token do Google. Ao concluir, redireciona à **/app.html** do portal, com o token no fragmento da URL para evitar enviá-lo na query ao servidor. O cookie temporário é removido no callback.

O e-mail só é guardado como verificado quando o Google retorna explicitamente **email_verified=true**. Ele pode ser usado como chave Pix apenas nesse caso. A ausência de credenciais Google desabilita a funcionalidade; não impede o uso das rotas de login e cadastro locais.

### 6.3 Contas, extrato e transferências — accounts-api

| Método e rota | Autenticação | Descrição |
|---|---|---|
| **GET /api/accounts/health** | Não | Verifica conexão com MariaDB |
| **GET /api/accounts/balance/me** | JWT | Saldo e estado da conta do titular autenticado |
| **GET /api/accounts/me** | JWT | Perfil, conta e chaves Pix existentes |
| **GET /api/accounts/transactions** | JWT | Extrato paginado e filtrável |
| **GET /api/accounts/lookup/{identifier}** | JWT | Consulta conta ou chave Pix e devolve titular mascarado |
| **GET /api/accounts/transactions/{id}** | JWT | Comprovante de uma transação à qual o titular tem acesso |
| **POST /api/accounts/transfers** | JWT | Transferência por número de conta ou identificador Pix |
| **GET /api/accounts/security/settings** | JWT | Contatos, preferências, estado do MFA e saldo disponível |
| **PUT /api/accounts/security/settings** | JWT | Atualiza contatos e preferências de notificação |
| **POST /api/accounts/security/phone/send-code** | JWT | Envia código SMS pelo provedor HTTP configurado |
| **POST /api/accounts/security/phone/verify** | JWT | Verifica o telefone com código de uso único |
| **GET /api/accounts/security/mfa** | JWT | Consulta estado de MFA transacional |
| **POST /api/accounts/security/mfa/setup** | JWT | Gera segredo e URI TOTP para configuração |
| **POST /api/accounts/security/mfa/enable** | JWT | Ativa MFA após confirmar um código TOTP válido |
| **DELETE /api/accounts/security/mfa** | JWT + TOTP | Desativa MFA após confirmar um código TOTP novo |
| **GET /api/accounts/security/sessions** | JWT | Lista sessões registradas do titular |
| **DELETE /api/accounts/security/sessions/{session_id}** | JWT | Revoga uma sessão do próprio titular |
| **GET /api/accounts/security/access-history** | JWT | Lista eventos recentes de login e autenticação |
| **POST /api/accounts/scheduled-transfers** | JWT + TOTP se MFA ativo | Agenda transferência e reserva saldo disponível |
| **GET /api/accounts/scheduled-transfers** | JWT | Lista agendamentos do titular |
| **DELETE /api/accounts/scheduled-transfers/{id}** | JWT | Cancela um agendamento e libera o saldo reservado |
| **GET /api/pix/keys** | JWT | Lista chaves gerenciadas da própria conta |
| **POST /api/pix/keys** | JWT | Cria ou recupera chave CPF, e-mail, aleatória ou telefone verificado |
| **DELETE /api/pix/keys/{key_id}** | JWT | Remove chave pertencente à própria conta |
| **POST /api/pix/transfers** | JWT | Transferência para uma chave Pix cadastrada |

O JWT deve ser enviado no cabeçalho **Authorization: Bearer <JWT>**.

A conta e o titular são extraídos do token. O cliente não escolhe um **customerId** ou **accountId** para acessar o próprio saldo ou executar uma transferência; isso reduz o risco de IDOR.

**Saldo**

**GET /api/accounts/balance/me** retorna os campos da conta, por exemplo:

    {
      "id": 1,
      "accountNumber": "00001-1",
      "balanceCents": 500000,
      "status": "active"
    }

**balanceCents** é centavos: **500000** representa R$ 5.000,00 no exemplo fictício.

**Perfil**

**GET /api/accounts/me** retorna **customerId**, **fullName**, **documentId**, **customerSince**, a conta (**id**, **accountNumber**, **balanceCents**, **status**) e **pixKeys** como lista de objetos **{type, value}**.

**Extrato**

**GET /api/accounts/transactions** aceita:

| Query | Padrão | Regra |
|---|---:|---|
| **limit** | 25 | Limitado entre 1 e 100 |
| **offset** | 0 | Limitado ao mínimo zero e ao máximo compatível com o MariaDB |
| **kind** | Sem filtro | **transfer** ou **payment**; outros valores são ignorados |

Resposta:

    {
      "total": 2,
      "limit": 25,
      "offset": 0,
      "items": [
        {
          "id": 123,
          "direction": "out",
          "kind": "transfer",
          "status": "success",
          "failureReason": null,
          "amountCents": 1500,
          "counterparty": "00002-2",
          "createdAt": "2026-10-27T18:00:00.000Z"
        }
      ]
    }

Os itens são ordenados pelos mais recentes. **direction** é **out** ou **in**. Tentativas recusadas por saldo insuficiente são persistidas no ledger e ficam visíveis no extrato de quem iniciou; elas não aparecem como entrada no extrato do destinatário.

**Consulta de destinatário**

**GET /api/accounts/lookup/{identifier}** aceita número da conta ou chave Pix. A consulta por número de conta tem prioridade se o texto casar com mais de um tipo de identificador. O resultado inclui **accountNumber**, **holderName** mascarado e **status**; a resposta não enumera o nome completo do cliente.

**Comprovante**

**GET /api/accounts/transactions/{id}** devolve **id**, **direction**, **kind**, **status**, **failureReason**, **amountCents**, **createdAt**, **billerName** e objetos **from** / **to** com **accountNumber** e **holderName**. Só o titular que participou da transação pode consultá-la. Para não revelar que uma transação de outra pessoa existe, a API retorna 404 também nesse caso.

**Transferência**

Corpo:

    {
      "destIdentifier": "00002-2",
      "amountCents": 1000
    }

Opcionalmente, inclua **billerName** (até 120 caracteres, usado para pagamento) e o cabeçalho **Idempotency-Key**. A chave deve ter no máximo 128 caracteres e aceitar apenas letras ASCII, números, ponto, sublinhado, til e hífen.

Resposta 201:

    {
      "transactionId": 123,
      "status": "success",
      "amountCents": 1000,
      "createdAt": "2026-10-27T18:00:00.000Z"
    }

Regras transacionais:
1. A origem sempre é a conta vinculada ao JWT.
2. O destino pode ser número de conta ou chave Pix conhecida.
3. Não é permitido transferir para a própria conta.
4. Origem e destino são travados por **SELECT ... FOR UPDATE** em ordem crescente de ID, evitando deadlocks entre transferências simultâneas cruzadas.
5. Conta de origem bloqueada retorna 403; destino indisponível retorna 409.
6. O saldo é verificado dentro da transação, depois das travas. Débito, crédito e registro de sucesso são confirmados atomicamente.
7. Saldo insuficiente retorna 422 e registra a tentativa recusada no ledger.
8. Com **Idempotency-Key**, uma repetição da mesma operação para a mesma origem reaproveita o resultado anterior, sem novo débito. Reutilizar a chave com dados diferentes retorna 409. Uma repetição de operação previamente recusada por saldo insuficiente retorna 422 novamente.

Sem **Idempotency-Key**, o servidor não tem como identificar de forma confiável uma repetição enviada como uma nova operação.

### 6.4 Chaves Pix simuladas

A API fica no accounts-api porque esse serviço é dono da tabela **pix_keys** e do ledger. Não há um segundo serviço ou ledger de transferências. Também não há integração com o SPI/DICT do Banco Central.

**Listar:** **GET /api/pix/keys** retorna **{"items":[...]}** com **id**, **type**, **value** e **createdAt**, limitado às chaves da própria conta.

**Criar:** **POST /api/pix/keys** recebe um dos tipos abaixo.

    {"keyType":"cpf"}

    {"keyType":"email"}

    {"keyType":"random"}

- **cpf:** reaproveita o CPF cadastrado/normalizado. Falta de CPF válido retorna 400. Se a chave já existir na conta, a atual é devolvida.
- **email:** exige e-mail verificado pelo Google (**email_verified=true**). Se não houver e-mail verificado, retorna 400. Uma chave do tipo e-mail existente pode ser atualizada quando o e-mail verificado muda.
- **random:** a chave é gerada no servidor; o cliente não escolhe seu valor. Pode haver mais de uma chave aleatória.

A criação exige conta ativa. Uma chave existente do tipo CPF/e-mail é devolvida com 200; uma nova chave é criada com 201.

**Excluir:** **DELETE /api/pix/keys/{key_id}** só remove chave da conta autenticada. Sucesso retorna 204, sem corpo.

**Transferir:** **POST /api/pix/transfers** aceita **pixKey** e **amountCents**. A chave precisa estar cadastrada. A operação é delegada ao mesmo fluxo transacional usado por transferências normais, incluindo **Idempotency-Key**.

    {
      "pixKey": "chave-cadastrada",
      "amountCents": 100
    }

Não há tela de gerenciamento das chaves Pix no frontend documentada atualmente; a referência da API também está em [docs/pix-api.md](../pix-api.md).

### 6.5 Pagamento de contas — payments-service

| Método e rota | Autenticação | Descrição |
|---|---|---|
| **GET /api/payments/health** | Não | Health HTTP do processo |
| **POST /api/payments/create** | JWT no cabeçalho | Registra pagamento via accounts-api |

Corpo obrigatório:

    {
      "billerName": "Concessionaria de Teste",
      "amountCents": 2500
    }

O nome do beneficiário deve ser um texto não vazio de até 120 caracteres, e **amountCents** deve ser inteiro positivo compatível com BIGINT. A requisição também precisa de **Authorization: Bearer <JWT>**. **Idempotency-Key** é opcional e repassado ao accounts-api.

O payments-service envia uma transferência interna para a conta **BILLERS-0**. O débito, o crédito e o registro do ledger pertencem ao accounts-api. Em caso de resposta HTTP de erro do accounts-api, o payments-service preserva o status e a mensagem de erro; se não conseguir comunicar-se com o serviço, responde 502. O serviço usa timeout configurável — 10 segundos no total por padrão, com timeout de conexão de 3 segundos — em vez de esperar indefinidamente.

Resposta bem-sucedida 201: corpo do comprovante retornado pelo accounts-api acrescido de **billerName**.

### 6.6 Health e métricas

- Cada serviço tem sua rota local **/health**.
- Auth-service e accounts-api executam **SELECT 1**; quando o banco está indisponível respondem 503 com uma mensagem genérica, mantendo detalhes técnicos apenas nos logs.
- O health do payments-service confirma que seu processo responde; não é uma verificação de ponta a ponta do banco nem garantia de que o accounts-api esteja acessível.
- Cada serviço tem **/metrics** no processo interno. O gateway bloqueia **/metrics** e **/api/{auth,accounts,payments,pix}/metrics** com 404 público. Prometheus deve consultar os alvos internos, não a API exposta ao usuário.

Métricas de aplicação:

| Métrica | Labels | Significado |
|---|---|---|
| **bank_http_requests_total** | **servico**, **rota**, **metodo**, **status** | Contagem de requisições HTTP |
| **bank_http_request_duration_seconds** | **servico**, **rota**, **metodo**, **status** | Histograma de duração HTTP em segundos |
| **bank_login_attempts_total** | **result** | Tentativas de login |
| **bank_signups_total** | **provider**, **result** | Cadastros por método/resultado |
| **bank_transfers_total** | **status** | Transferências processadas |
| **bank_payments_total** | **status** | Pagamentos processados |

As requisições de health e metrics também contam na métrica HTTP. Rotas sem correspondência usam **rota="unmatched"** para evitar cardinalidade ilimitada por paths aleatórios. Métricas de processo e runtime usam nomes padrão do Python/Prometheus.

## 7. Banco de dados e inicialização

O schema fica em [db/mariadb](../../db/mariadb):

| Arquivo | Finalidade |
|---|---|
| **001_schema.sql** | Esquema completo, índices, sequência de números de conta e seed de demonstração |
| **002_app_role.sh** | Cria/atualiza o usuário de runtime `bank_app` com privilégios mínimos de leitura e escrita |
| **003_zabbix_monitor.sh** | Cria/atualiza `zbx_monitor` com privilégios de monitoramento do MariaDB |

Tabelas centrais:

- **customers:** titular, nome, documento opcional após migração e data de criação.
- **users:** credencial e método de autenticação (**local** ou **google**), username/senha quando local, identificador Google e estado de verificação do e-mail.
- **accounts:** número de conta, titular (nulo para conta de sistema), saldo inteiro em centavos e estado (**active** ou outro estado de bloqueio).
- **transactions:** origem, destino, valor em centavos, tipo (**transfer** ou **payment**), status (**success** ou **failed**), motivo da falha, data e, após a migração, chave de idempotência e nome do beneficiário.
- **pix_keys:** tipo (**cpf**, **email**, **random**), valor único, conta proprietária e data de criação.

Os dados de seed incluem usuários sintéticos **cliente1** a **cliente5**, contas de demonstração e a conta de sistema **BILLERS-0**. No seed original a senha de teste é **teste123**. Essas credenciais servem somente ao laboratório local; substitua/remova dados de teste em qualquer ambiente próprio.

### Banco/volume novo versus já existente

Os arquivos de **/docker-entrypoint-initdb.d** são aplicados automaticamente pelo contêiner oficial MariaDB na primeira inicialização de um volume vazio. Eles não são reaplicados automaticamente quando **mariadb_data** já contém um banco inicializado.

Para um volume MariaDB existente, faça backup antes de executar [scripts/migrate-db.sh](../../scripts/migrate-db.sh). O script reaplica `001_schema.sql` e os scripts de contas `002_app_role.sh` e `003_zabbix_monitor.sh`. Como o schema usa `CREATE TABLE IF NOT EXISTS` e seeds com `INSERT IGNORE`, ele cria objetos e linhas ausentes, mas não altera a definição de tabelas já existentes. Esse script também não converte nem importa dados de PostgreSQL; para preservar dados de outro mecanismo, é necessária uma migração de dados separada, revisada e validada.

## 8. Segurança implementada e limites

### Controles implementados no backend

- JWT assinado com **HS256**, **exp** obrigatório e **customerId** inteiro obrigatório para tokens de acesso. O segredo deve ser aleatório e ter ao menos 32 caracteres.
- Tokens de acesso e tokens **state** do OAuth têm propósitos separados; state OAuth tem vida curta e não serve como token de acesso.
- Login e cadastro usam bcrypt; username inexistente também aciona bcrypt para reduzir a diferença de tempo entre falha por usuário inexistente e senha incorreta.
- SQL parametrizado no repositório; erros inesperados são convertidos em **500 {"error":"erro interno"}** sem detalhes internos para o cliente.
- Detalhes de erro do MariaDB são reduzidos para a mensagem primária antes de gravar logs, para evitar expor CPF/e-mail em **DETAIL**.
- Corpo HTTP limitado a 100 KiB; documentação interativa OpenAPI desabilitada.
- Imagens de serviço executam com usuário sem root (**app**, UID 10001).
- APIs de conta derivam identidade do JWT; extrato/comprovante não revelam operações de outros titulares.
- Transferências usam transação, locks em ordem determinística e idempotência opcional para impedir débitos duplicados por repetição da mesma chave.
- Sessões de login são registradas no MariaDB; tokens recentes incluem um identificador de sessão (`sid`) validado em rotas autenticadas, permitindo revogar uma sessão e registrar eventos de acesso.
- O MFA transacional usa TOTP e segredos criptografados no backend. Quando ativo, transf., Pix, pagamento NFC e transferências agendadas exigem um código válido e não reutilizado.
- Transferências agendadas reservam saldo sob lock no banco; transferências comuns e pagamentos só podem gastar saldo não reservado. Cancelamento ou falha libera a reserva; o worker confirma as operações vencidas no mesmo ledger.
- A chave Pix por telefone só fica disponível após verificação do telefone. O envio depende de um provedor HTTP externo configurado em `SMS_PROVIDER_URL` e `SMS_PROVIDER_TOKEN`; sem ele, o backend recusa o envio e não simula SMS.
- OAuth compara **state** com cookie **HttpOnly; SameSite=Lax** e valida o ID token Google.
- Logs JSON não registram access logs Uvicorn por padrão; o gateway também normaliza a rota de consulta para não armazenar CPF/e-mail presentes em **/lookup/{identifier}**.

### Controles que pertencem à infraestrutura

O rate limit por IP, limites adicionais de borda, métodos permitidos e bloqueio público de **/metrics** pertencem ao firewall/gateway. Não confunda esses controles com rate limiting dentro da aplicação: o backend não implementa limitação distribuída de tentativas de login. Consulte a documentação de [segurança do projeto](../../security/README.md) e [firewall](../../apps/firewall/README.md).

### Limitações conhecidas

- O banco é uma instância MariaDB no Compose; não há failover automático real do banco.
- O tráfego entre contêineres não usa TLS por padrão.
- O JWT compartilha segredo HS256 entre emissor e consumidor; rotação formal e gestão avançada de chaves não são implementadas como solução de produção.
- O gerenciamento Pix e a verificação por telefone são simulados/locais: não consultam DICT nem liquidam pagamentos reais; o envio de OTP depende de um provedor SMS externo configurado.
- O health do payments-service é apenas health HTTP do processo.
- O OAuth Google depende de credenciais e URLs válidas configuradas pelo operador.
- As rotas e o esquema não representam, por si só, conformidade regulatória ou certificação de segurança.

## Entrada web HTTPS validada (14/11/2026)

```bash
cd ~/Projects/CJ-PROJECT
bash scripts/up-cjbank-local.sh
bash scripts/test-cjbank-local.sh
```

O HTTPS foi validado no Debian: `curl` com confiança padrão retornou `HTTP 200` para frontend, login HTML e health checks Auth/Accounts/Payments, e o certificado passou na verificação de nome `cjbank.com`. **Não equivale a testes E2E de autenticação/transferências**; a aplicação mantém dados e rotas internas sem alteração funcional neste trabalho de documentação. O callback Google, se configurado, deve coincidir com `GOOGLE_CALLBACK_URL=https://cjbank.com/api/auth/google/callback`; OAuth não foi testado e pode exigir domínio público sob controle do operador.

Os exemplos HTTP seguintes são históricos do modo base. Para troubleshooting de TLS, CA, `/etc/hosts` e logs consulte [HTTPS_LOCAL_CJBANK.md](../HTTPS_LOCAL_CJBANK.md).

## 9. Executar a aplicação

### 9.1 Pré-requisitos

- Git
- Docker Engine e Docker Compose plugin
- OpenSSL para gerar segredos
- Acesso ao repositório

### 9.2 Preparar variáveis

Na raiz do repositório:

    cp infra/.env.example infra/.env
    openssl rand -hex 32

Edite **infra/.env** e preencha pelo menos **MARIADB_ROOT_PASSWORD**, **DB_APP_PASSWORD**, **JWT_SECRET** e **GRAFANA_ADMIN_PASSWORD**. Gere segredos distintos; o comando OpenSSL pode ser executado separadamente para cada segredo. Confira também **MARIADB_DATABASE** e as configurações Google, caso vá usar OAuth.

### 9.3 Subir o stack principal

Na raiz do repositório:

    docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build

Para ver o estado:

    docker compose --env-file infra/.env -f infra/docker-compose.yml ps -a

Para acompanhar logs:

    docker compose --env-file infra/.env -f infra/docker-compose.yml logs -f auth-service accounts-api payments-service

Para verificar manualmente os endpoints públicos da borda local:

    curl -i http://localhost:8080/api/auth/health
    curl -i http://localhost:8080/api/accounts/health
    curl -i http://localhost:8080/api/payments/health

O acesso padrão ao gateway passa pelo firewall local. As portas e políticas estão definidas em **infra/docker-compose.yml**; não presuma que os contêineres de API sejam publicados diretamente.

### 9.4 Derrubar o stack principal

    docker compose --env-file infra/.env -f infra/docker-compose.yml down

Isso mantém o volume persistente do banco. Para remover também os dados persistidos, somente depois de confirmar que não precisa deles:

    docker compose --env-file infra/.env -f infra/docker-compose.yml down -v

**Atenção:** **down -v** apaga o volume do banco desse projeto Compose.

## 10. Desenvolvimento local de um serviço

O caminho recomendado para uso normal é o Docker Compose. Para desenvolver um serviço sem contêiner, use Python 3.12, um ambiente virtual e um MariaDB de laboratório com o schema de **db/mariadb** aplicado.

Exemplo para executar o accounts-api a partir da pasta **apps/backend**:

    python3.12 -m venv .venv
    . .venv/bin/activate
    python -m pip install -r accounts-api/requirements-dev.txt
    export DB_HOST=localhost
    export DB_PORT=3307
    export DB_USER=bank_app
    export DB_PASSWORD='senha-do-usuario-bank-app'
    export DB_NAME=banco_aurora
    export JWT_SECRET="$(openssl rand -hex 32)"
    export PORT=3000
    PYTHONPATH=accounts-api:common python -m accounts_api

O exemplo usa a porta de host **3307** que o Compose publica para o MariaDB por padrão. Use os valores reais do seu **infra/.env**. Não reutilize o banco de demonstração para testes destrutivos. Para auth-service, instale **auth-service/requirements-dev.txt**, configure também **JWT_EXPIRES_IN** e opcionalmente **GOOGLE_CLIENT_ID**, **GOOGLE_CLIENT_SECRET** e **GOOGLE_CALLBACK_URL**, então execute **PYTHONPATH=auth-service:common python -m auth_service**. Para payments-service, instale **payments-service/requirements-dev.txt**, configure **ACCOUNTS_API_URL** e inicie com **PYTHONPATH=payments-service:common python -m payments_service**.

## 11. Testes e qualidade

### 11.1 Suíte completa em Docker — recomendada

A suíte usa um MariaDB **efêmero** diferente do banco de demonstração. Execute na raiz:

    docker compose -f infra/docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from backend-tests

Depois que a suíte terminar, remova os contêineres e o volume temporário:

    docker compose -f infra/docker-compose.test.yml down -v

Esses testes executam operações reais no MariaDB de teste. Não aponte as variáveis de um teste de integração para dados de produção.

### 11.2 Suíte local

A partir de **apps/backend**:

    python3.12 -m venv .venv
    . .venv/bin/activate
    python -m pip install -r requirements-test.txt
    sh run-tests.sh

Os testes unitários rodam sem banco; os de integração dependem das variáveis **DB_HOST**, **DB_PORT**, **DB_USER**, **DB_PASSWORD** e **DB_NAME**, e são pulados quando o banco de teste não é configurado. A suíte não deve escrever no banco usado por pessoas.

Cobertura organizada por componente:

- **common:** middlewares ASGI, limites de corpo, formato JSON dos logs, configuração, segurança/JWT, utilitários e helpers de teste.
- **auth-service:** regras de CPF, senhas bcrypt, login/cadastro, JWT, configuração, contratos de rotas e fluxos Google.
- **accounts-api:** domínio e presenters, payloads, Pix, regras de serviço, contrato SQL/modelos, extrato, transferências, hardening e idempotência.
- **payments-service:** parsing, timeout/configuração, encaminhamento HTTP e contrato de pagamento.
- **Testes golden:** compara saídas selecionadas com vetores obtidos do código JavaScript original, para manter compatibilidade de contrato.

Os testes de integração escrevem registros e podem realizar transferências no banco de teste. Eles usam identificadores próprios para permitir reexecução. Nunca os execute contra o banco da demonstração sem saber quais dados serão gravados.

### 11.3 Ruff e mypy

A configuração compartilhada está em **apps/backend/pyproject.toml**; cada serviço também tem uma configuração local para pytest. Com as dependências de desenvolvimento instaladas:

    cd apps/backend
    ruff check .
    ruff format --check .

O mypy está configurado, mas não é parte do gate descrito pelo README atual. Ao mudar lógica de negócio, drivers, schema ou contratos HTTP, rode a suíte completa, Ruff e os checks de infraestrutura relevantes.

### 11.4 Resultado de teste registrado em 29/10/2026

Na execução local registrada durante a integração da branch `TESTE2` à `main`, a suíte rodou contra um MariaDB temporário. O preflight do driver `asyncmy` conectou ao banco e executou `SELECT 1`.

| Componente | Resultado observado |
|---|---:|
| common | 75 passed, 2 skipped |
| auth-service | 121 passed, 2 warnings |
| accounts-api | 140 passed, 1 warning |
| payments-service | 32 passed, 1 warning |
| **Total** | **368 passed, 2 skipped** |

As warnings do pytest não foram falhas; os dois skips pertencem aos testes de common. Esses números descrevem aquela execução e não garantem a contagem de outro checkout. Reexecute a suíte no ambiente atual e consulte GitHub Actions para confirmar um commit específico.

Resultados complementares de firewall, rede, validador extremo e roteiro E2E estão registrados em [docs/validation-2026-10-29.md](../validation-2026-10-29.md).

## 12. Logs e diagnóstico

Todos os eventos da aplicação são escritos em JSON no stdout, com os campos básicos **level**, **service**, **event** e **timestamp**, mais campos contextuais. Os níveis estruturados usados pela aplicação são **debug**, **info**, **warn**, **error** e **fatal**.

Eventos úteis para diagnóstico incluem **startup**, **startup_error**, **db_connect_retry**, **db_connected**, **health_check_failed**, **login_attempt**, **signup**, **transfer_attempt**, **payment_attempt**, **google_login** e **unhandled_error**. Nunca publique logs completos com tokens ou segredos.

Comandos úteis:

    docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=200 auth-service
    docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=200 accounts-api
    docker compose --env-file infra/.env -f infra/docker-compose.yml logs --tail=200 payments-service
    docker compose --env-file infra/.env -f infra/docker-compose.yml exec db sh /usr/local/bin/db-healthcheck.sh

Mensagens comuns:

- **Serviço encerra na inicialização:** confira as variáveis obrigatórias, a força de **JWT_SECRET** e o log **startup_error**.
- **Auth/accounts ficam unhealthy:** verifique se o MariaDB está saudável, se **DB_HOST**, **DB_PORT**, **DB_USER**, **DB_PASSWORD** e **DB_NAME** batem com a configuração do Compose e se o usuário **bank_app** tem permissões.
- **Google OAuth não funciona:** confirme se **GOOGLE_CLIENT_ID**, **GOOGLE_CLIENT_SECRET** e **GOOGLE_CALLBACK_URL** estão preenchidas, se **GOOGLE_CALLBACK_URL** corresponde exatamente à URL cadastrada no projeto Google e se **PORTAL_BASE_URL** aponta para o portal correto.
- **Pagamento retorna 502:** verifique conectividade e saúde entre payments-service e accounts-api, bem como **ACCOUNTS_API_URL**.
- **401 nas APIs de conta:** confira se o token é válido, se não expirou e se o **JWT_SECRET** é o mesmo no auth-service e no accounts-api.
- **Transferência retorna 422:** a regra de saldo insuficiente é esperada; confirme o saldo da conta de origem e o valor inteiro em centavos.
- **Métricas retornam 404 pela borda:** é comportamento intencional; use o alvo interno do Prometheus.

## 13. Atualizações e manutenção

- Mantenha dependências runtime fixadas nos **requirements.txt**. Ao atualizá-las, rode testes e checks de qualidade em todos os serviços afetados.
- Não mova SQL para rotas ou serviços: mantenha consultas em repositórios e entradas parametrizadas.
- Mudanças em nomes de métricas, labels, logs, status HTTP, campos camelCase ou semântica do ledger podem afetar dashboards, alertas, autoscaler e frontend; trate esses elementos como contratos.
- Mudanças no schema precisam considerar banco novo e volume existente. Os scripts de inicialização do MariaDB não se reaplicam sozinhos a um volume já inicializado; crie/aplique uma migração explícita e documente o procedimento de backup.
- Não troque MariaDB por outro banco alterando apenas a imagem/container: o driver, pool, SQL, migrações, restrições, sequência, concorrência e testes atuais são específicos de MariaDB.

## 14. Referências do repositório

- [Documentação de migração Node → Python](../backend-python-migration.md)
- [Especificação da API Pix simulada](../pix-api.md)
- [Configuração do Compose principal](../../infra/docker-compose.yml)
- [Compose de testes](../../infra/docker-compose.test.yml)
- [Schema e migrações do banco](../../db/mariadb)
- [Script de migração de volume existente](../../scripts/migrate-db.sh)
- [Controles de segurança](../../security/README.md)
- [Firewall HTTP](../../apps/firewall/README.md)
- [Gateway Nginx](../../apps/gateway/nginx.conf)
