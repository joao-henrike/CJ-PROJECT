# Segurança — Banco Aurora (laboratório fictício)

> **Documentação técnica consolidada (03/11/2026):** [índice atualizado, diagramas Draw.io, operação, serviços, segurança e validação](../docs/README.md). Este guia histórico/especializado permanece disponível e foi preservado.

## Controles implementados

- Dados e contas de teste são sintéticos; nunca use dados ou credenciais reais.
- Os segredos de execução ficam em `infra/.env` (ignorado pelo Git). O Compose recusa senhas vazias e a aplicação recusa `JWT_SECRET` curto ou com valor de exemplo. Gere segredos novos e distintos com `openssl rand -hex 32`; `DB_APP_PASSWORD` deve ser hexadecimal para que o script de bootstrap gere o SQL sem ambiguidades.
- O MariaDB inicializa o usuário de execução `bank_app`, separado da conta administrativa `root`; o usuário recebe somente SELECT, INSERT, UPDATE e DELETE no banco da aplicação. As APIs usam apenas o usuário de execução.
- O firewall HTTP é o único serviço de aplicação publicado no host e fica vinculado a `127.0.0.1`; gateways não publicam portas. Veja `apps/firewall/README.md` para regras, limites e topologia das redes.
- O gateway remove os prefixos das APIs. O firewall limita métodos, conexões, tamanho do corpo e taxa por IP; não registra query strings e bloqueia as rotas `/metrics` publicamente.
- OAuth Google exige state assinado, expiração curta e correspondência com cookie `HttpOnly; SameSite=Lax` do navegador. O cookie é removido após o callback.
- Transferências derivam a conta de origem do JWT, travam origem/destino em ordem determinística e atualizam saldo/ledger na mesma transação. Contas bloqueadas não podem enviar ou receber. `Idempotency-Key` evita débitos duplicados em repetição da mesma operação.
- MFA transacional TOTP é opcional por titular; quando ativo, exige um código válido nas transferências, transferências Pix, pagamentos NFC e agendamentos. O segredo é criptografado em repouso com Fernet, e o contador TOTP é persistido para impedir reutilização.
- Sessões emitidas por login local, cadastro e OAuth são registradas no MariaDB; a API confere a revogação de cada token com `sid` e mantém histórico de eventos de autenticação.
- Transferências agendadas reservam o saldo em `blocked_balance_cents`. Transferências normais e pagamentos não podem gastar o valor reservado; execução, cancelamento e falha atualizam saldo/reserva e ledger no banco.
- Chave Pix por telefone exige verificação de OTP. O envio real depende de `SMS_PROVIDER_URL` e `SMS_PROVIDER_TOKEN`, um provedor HTTP externo compatível; nenhum SMS é enviado sem configuração.
- O cadastro normaliza e verifica CPFs antes de gravá-los; `document_id` também tem uma restrição de unicidade sobre o valor armazenado. `scripts/migrate-db.sh` não audita nem corrige CPFs duplicados em dados históricos e não instala uma restrição de unicidade baseada em uma expressão normalizada. Antes de importar dados antigos, faça uma auditoria separada de duplicatas.
- Tentativas de transferência recusadas aparecem apenas no extrato de quem as iniciou; o destinatário não recebe o número de conta de origem nem comprovante da tentativa.
- Logs de autenticação e pagamento evitam gravar username, e-mail, IP do cliente ou nome livre do beneficiário. Os comprovantes persistem e devolvem o nome de beneficiário informado no pagamento.

## Instalação e banco existente

1. Copie `infra/.env.example` para `infra/.env` e configure valores aleatórios para `MARIADB_ROOT_PASSWORD`, `DB_APP_PASSWORD`, `JWT_SECRET` e `GRAFANA_ADMIN_PASSWORD`. Não reutilize senhas entre superusuário e aplicação.
2. Para banco novo, inicie o Compose normalmente: os scripts em `db/mariadb` são executados automaticamente pelo MariaDB no primeiro start.
3. Para um volume MariaDB já inicializado, faça backup e execute `bash scripts/migrate-db.sh` com o banco em execução para reaplicar o esquema idempotente. A rotina não importa nem converte os dados do PostgreSQL anterior. Scripts de inicialização do MariaDB não são reaplicados automaticamente a volumes existentes.
4. O autoscaler do Compose fica desativado por padrão porque o acesso a `/var/run/docker.sock` equivale a controle privilegiado do host. Ative-o conscientemente com o perfil `autoscaling`.

## Limitações restantes

- O stack é um MVP/laboratório: o MariaDB continua sendo uma instância única; não há failover automático real de banco/gateway.
- O Ingress Kubernetes ainda exige configuração de domínio, certificado TLS e políticas de rede pelo operador. O tráfego entre contêineres não usa TLS por padrão.
- O rate limit do firewall é por IP e protege a borda; não substitui controle distribuído de abuso nem limitação na aplicação. Se houver proxy/CDN, configure explicitamente os proxies confiáveis e não aceite X-Forwarded-For arbitrário.
- Clientes sem CPF, como contas Google, podem criar chave Pix aleatória; chave por e-mail só fica disponível quando o Google confirmou `email_verified=true`; chave por telefone exige verificação. O perfil web disponibiliza gerenciamento de chaves e controles de conta. Consulte `docs/pix-api.md`.
- O JWT HS256 é validado pelas APIs com um segredo compartilhado. Para ambientes de maior risco, prefira assinatura assimétrica ou um serviço de identidade separado e rotação formal de chaves.
- Contas e pagamentos aqui são fictícios. Não use esse projeto para movimentar dinheiro real nem como evidência de conformidade regulatória.

## Evidências de validação (29/10/2026)

Durante a consolidação da `main`, foram reportadas execuções locais com:

- `scripts/test-firewall.sh`: passou; inclui health da borda, proteção de rotas internas/arquivos, métodos HTTP e CORS restrito às origens locais do Expo.
- `scripts/test-network.sh`: passou; inclui sub-redes IPAM, redes internas, participação dos containers, resolução DNS, acesso ao MariaDB, rotas públicas e saúde dos targets Prometheus.
- `scripts/validate-extreme.sh`: 24 PASS, 0 FAIL, 0 WARN e 2 SKIP. Os skips registrados foram validação de JSX que requer Expo/Babel e Ruff ausente no host.
- Roteiro E2E complementar: 59 PASS, 0 FAIL; verificou autenticação, persistência, operações temporárias, idempotência, Pix, ledger e cenários negativos. O registro descritivo está em [docs/validation-2026-10-29.md](../docs/validation-2026-10-29.md).

Esses resultados são evidência de uma execução de laboratório em 29/10/2026; não constituem pentest independente, certificação, garantia de ausência de vulnerabilidades ou status do GitHub Actions. Verifique a execução de CI associada ao SHA que pretende publicar e repita os testes no ambiente de destino.

## Testes de segurança sugeridos

Use exclusivamente o laboratório autorizado e os dados sintéticos do repositório: força bruta controlada para verificar o rate limit, chamadas a rotas de métricas pela borda, tentativas de transferência com conta bloqueada, replay da mesma `Idempotency-Key`, CPFs com/sem máscara e indisponibilidade deliberada de um serviço.

Referências gerais: NIST CSF 2.0 · ISO/IEC 27001:2022 · ISO 31000:2018 · NIST SP 800-61 Rev. 3.

- O módulo Pix permanece dentro do `accounts-api` para usar o único dono da tabela de chaves e o ledger de transferências; não há serviço/ledger duplicado. Ele não se integra ao SPI/DICT do Banco Central e não movimenta dinheiro real.
