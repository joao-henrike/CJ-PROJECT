# Segurança — Banco Aurora (laboratório fictício)

## Controles implementados

- Dados e contas de teste são sintéticos; nunca use dados ou credenciais reais.
- Os segredos de execução ficam em `infra/.env` (ignorado pelo Git). O Compose recusa segredos obrigatórios vazios e a aplicação recusa `JWT_SECRET` curto ou com valor de exemplo. Gere valores independentes com `openssl rand -hex 32`, incluindo `DB_EXPORTER_PASSWORD`, `ZABBIX_DB_PASSWORD`, `ZABBIX_DB_ROOT_PASSWORD` e `ZABBIX_ADMIN_PASSWORD`.
- O banco inicializa um usuário de execução `bank_app`, separado do superusuário `POSTGRES_USER`. As APIs usam apenas o usuário de execução. O `postgres-exporter` usa a role separada `prometheus_exporter`, concedida a `pg_monitor` apenas para leitura de estatísticas; o segredo é configurado por `DB_EXPORTER_PASSWORD`.
- O firewall HTTP é a única entrada de aplicação publicada em `127.0.0.1`; a interface do Zabbix também fica disponível somente em `127.0.0.1:8082` para administração local. O MySQL do Zabbix, Zabbix Server, Agent 2 e `postgres-exporter` não publicam portas no host. Veja `apps/firewall/README.md` para regras e limites da borda.
- O gateway remove os prefixos das APIs. O firewall limita métodos, conexões, tamanho do corpo e taxa por IP; não registra query strings e bloqueia as rotas `/metrics` publicamente. O endpoint do `postgres-exporter` é acessível apenas na rede Docker de observabilidade, não pela borda HTTP.
- OAuth Google exige state assinado, expiração curta e correspondência com cookie `HttpOnly; SameSite=Lax` do navegador. O cookie é removido após o callback.
- Transferências derivam a conta de origem do JWT, travam origem/destino em ordem determinística e atualizam saldo/ledger na mesma transação. Contas bloqueadas não podem enviar ou receber. `Idempotency-Key` evita débitos duplicados em repetição da mesma operação.
- CPF é guardado apenas com dígitos, verificado contra duplicatas e usado como chave Pix quando informado no cadastro. A migração do banco interrompe se encontrar CPFs duplicados após normalização, em vez de escolher um registro silenciosamente.
- Tentativas de transferência recusadas aparecem apenas no extrato de quem as iniciou; o destinatário não recebe o número de conta de origem nem comprovante da tentativa.
- Logs de autenticação e pagamento evitam gravar username, e-mail, IP do cliente ou nome livre do beneficiário. Os comprovantes persistem e devolvem o nome de beneficiário informado no pagamento.

## Instalação e banco existente

1. Copie `infra/.env.example` para `infra/.env` e configure segredos fortes e independentes para `POSTGRES_PASSWORD`, `DB_APP_PASSWORD`, `DB_EXPORTER_PASSWORD`, `JWT_SECRET`, `GRAFANA_ADMIN_PASSWORD`, `ZABBIX_DB_PASSWORD`, `ZABBIX_DB_ROOT_PASSWORD` e `ZABBIX_ADMIN_PASSWORD` (esta última com pelo menos 24 caracteres). Não reutilize senhas entre componentes.
2. Para banco novo, inicie o Compose normalmente: os scripts em `db/init` são executados automaticamente pelo Postgres no primeiro start.
3. Para banco/volume já inicializado, faça backup e execute `bash scripts/migrate-db.sh` com o banco em execução. Se a migração detectar CPFs duplicados após normalização, resolva os conflitos e execute-a novamente. Scripts de inicialização do Postgres não são reaplicados automaticamente a volumes existentes.
4. O autoscaler do Compose fica desativado por padrão porque o acesso a `/var/run/docker.sock` equivale a controle privilegiado do host. Ative-o conscientemente com o perfil `autoscaling`. O Alloy também monta esse socket para descobrir logs de containers: marcar o bind como `:ro` não limita as operações da API do daemon Docker. Mantenha o socket inacessível para serviços sem necessidade, considere um proxy/socket broker com API allowlist e reavalie essa decisão antes de uso remoto.

## Monitoramento de logs e alertas

- Alloy coleta logs de containers via Docker e os envia ao Loki; as linhas completas continuam no Loki para investigação. O PostgreSQL envia eventos de conexão/desconexão, espera por locks, checkpoints e erros para stderr, coletado pelo Alloy. A configuração não habilita log de todas as queries, reduzindo o risco de copiar parâmetros sensíveis para o armazenamento de logs.
- O Zabbix Agent 2 consulta o Loki por LogQL e envia para o Zabbix apenas contagens agregadas de erros críticos, falhas de banco, HTTP 5xx, autenticação, operações transacionais com falha e sinais de segurança. O agente não monta o socket Docker e não copia linhas brutas para o histórico do Zabbix.
- Prometheus coleta métricas, inclusive a disponibilidade do PostgreSQL por `postgres-exporter`, e mantém regras próprias para falhas de banco e HTTP 5xx. Prometheus não é um sistema de armazenamento de logs.
- Os alertas ficam visíveis nas interfaces configuradas; receivers externos, e-mail, SMS ou chat não são ativados automaticamente. Configure canais, credenciais e testes de entrega separadamente se forem necessários.
- O usuário `Admin` do Zabbix tem senha alterada pelo bootstrap usando `ZABBIX_ADMIN_PASSWORD`; a senha deve ser diferente de todas as demais credenciais.

## Limitações restantes

- O stack é um MVP/laboratório: o Postgres continua sendo uma instância única; não há failover automático real de banco/gateway.
- O Ingress Kubernetes ainda exige configuração de domínio, certificado TLS e políticas de rede pelo operador. O tráfego entre contêineres não usa TLS por padrão.
- O rate limit do firewall é por IP e protege a borda; não substitui controle distribuído de abuso nem limitação na aplicação. Se houver proxy/CDN, configure explicitamente os proxies confiáveis e não aceite X-Forwarded-For arbitrário.
- A integração Zabbix/Loki usa padrões de texto e janelas de cinco minutos; é um detector de sinais, não uma garantia de classificar todos os eventos nem um SIEM completo. Revise os padrões para qualquer novo formato de log e configure retenção/alertas conforme a política do ambiente.
- Clientes sem CPF, como contas Google, podem criar chave Pix aleatória; chave por e-mail só fica disponível quando o Google confirmou `email_verified=true`. A API de gerenciamento Pix é backend-only; ainda não há tela no frontend. Consulte `docs/pix-api.md`.
- O JWT HS256 é validado pelas APIs com um segredo compartilhado. Para ambientes de maior risco, prefira assinatura assimétrica ou um serviço de identidade separado e rotação formal de chaves.
- Contas e pagamentos aqui são fictícios. Não use esse projeto para movimentar dinheiro real nem como evidência de conformidade regulatória.

## Testes de segurança sugeridos

Use exclusivamente o laboratório autorizado e os dados sintéticos do repositório: força bruta controlada para verificar o rate limit, chamadas a rotas de métricas pela borda, tentativas de transferência com conta bloqueada, replay da mesma `Idempotency-Key`, CPFs com/sem máscara e indisponibilidade deliberada de um serviço.

Referências gerais: NIST CSF 2.0 · ISO/IEC 27001:2022 · ISO 31000:2018 · NIST SP 800-61 Rev. 3.

- O módulo Pix permanece dentro do `accounts-api` para usar o único dono da tabela de chaves e o ledger de transferências; não há serviço/ledger duplicado. Ele não se integra ao SPI/DICT do Banco Central e não movimenta dinheiro real.
