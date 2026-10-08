# Seguranca do laboratorio — Banco Aurora (fictício)

## Regras seguidas neste MVP

- Todos os dados são fictícios/sintéticos (clientes, CPFs, contas, saldos).
- Nenhuma credencial real aparece neste repositório. `infra/.env` é
  gitignored; apenas `infra/.env.example` (com placeholders) é versionado.
- Segredos (senha do Postgres, `JWT_SECRET`, senha do Grafana) são lidos de
  variáveis de ambiente, nunca hardcoded no código ou nos arquivos YAML.
- O gateway (Nginx) é o único ponto de entrada do plano transacional a partir
  da rede do host; os demais serviços só são alcançáveis dentro da rede
  Docker `bank_net`.
- A coleta de logs usa Grafana Alloy, não Promtail. O Alloy lê os arquivos `json-file` do Docker em modo somente leitura e não recebe `/var/run/docker.sock`.
- O PostgreSQL não publica a porta no host. O acesso do plano transacional é somente por `db:5432` na rede Docker; para administração local, use `docker compose exec db` ou um encaminhamento controlado e temporário.
- Prometheus, Alertmanager, node-exporter, cAdvisor e Loki não publicam portas no host. O Grafana é o único componente de observabilidade exposto para uso humano e fica limitado a `127.0.0.1:3001`, com acesso anônimo desativado.
- Logs transacionais são minimizados antes do armazenamento: identificadores como `username`, `email`, IP e IDs internos são pseudonimizados, enquanto senha, token, documento, nome, valor e identificador de destino são redigidos. O Alloy aplica uma segunda camada de redaction para PII textual antes do envio ao Loki.
- O plano de observabilidade (`observability_net`) é uma rede separada do
  plano transacional — só o Prometheus tem uma perna nas duas, pelo motivo
  estritamente necessário de fazer scrape dos serviços do banco.
- `accounts-api` nunca aceita a conta de origem da transferência vinda do
  cliente — ela é sempre derivada do JWT autenticado, e a consulta de saldo
  usa `/balance/me` (não `/balance/:id`) para eliminar qualquer superfície de
  IDOR (não há como um cliente "adivinhar" o id de conta de outro cliente).

## Cadastro e login com Google

- Senha de cadastro local exige mínimo de 8 caracteres; CPF, quando
  informado, passa por validação de dígito verificador antes de ser aceito.
- O gateway aplica rate limiting antes do auth-service: `POST /login` aceita em média 30 requisições/minuto por IP,
  com burst de 10, e `POST /signup` 10/minuto, com burst de 5. Excesso retorna `429` e `Retry-After: 60`.
  Isso reduz brute force e criação automatizada de contas antes do custo de bcrypt; proteção distribuída e controles
  adicionais por identidade continuam como hardening posterior.
- O `state` do OAuth é um JWT assinado com o mesmo segredo da aplicação, de curta
  duração (5 min), e é vinculado ao navegador por um cookie host-only, `HttpOnly`,
  `SameSite=Lax`, com consumo único. O callback só prossegue quando o `state`
  retornado pelo Google coincide com o valor emitido para aquele navegador.
- Transferências e pagamentos exigem `Idempotency-Key`. A combinação é limitada
  ao cliente autenticado + escopo da operação e ao fingerprint do payload. O
  resultado concluído fica persistido por 24 horas para retries seguros.
- `GOOGLE_CLIENT_SECRET` segue a mesma regra de todo segredo neste projeto:
  só em variável de ambiente, nunca no repositório.

## Chaves Pix e resolução de identificador

`/transfers` e `/lookup` aceitam tanto número de conta quanto chave Pix no
mesmo campo (`destIdentifier`). A classificação pagamento/transferência é
sempre derivada do **número de conta resolvido no servidor**, nunca do
identificador bruto enviado pelo cliente — isso evita que uma chave Pix mal
formada ou coincidente engane a classificação.

## Simplificações conhecidas do MVP (a endurecer no Sprint 2/3)

- O usuário do Postgres (`POSTGRES_USER`) é efetivamente super-usuário do
  banco de dados de desenvolvimento — em produção/Sprint 2, criar um usuário
  de aplicação com `GRANT` restrito apenas às tabelas necessárias (princípio
  do menor privilégio).
- O `accounts.status` é aplicado no caminho transacional: origem e destino são
  lidos sob `SELECT ... FOR UPDATE` e qualquer conta diferente de `active` é
  recusada antes de débito/crédito.
- Não há rate limiting no `/api/auth/login` — é exatamente essa ausência que
  o cenário de "pico de autenticações malsucedidas" (Sprint 2) deve explorar
  e depois mitigar.
- A comunicação entre contêineres não usa TLS (tráfego interno em texto
  claro dentro da rede Docker) — aceitável para o ambiente de laboratório
  isolado, mas deve ser citado como gap na análise de risco.
- Chaves SSH: ao provisionar a VM/nuvem (Binario.cloud ou equivalente), usar
  autenticação por chave (nunca senha) e desabilitar login root direto —
  regra do manual do projeto, não implementada neste repositório porque
  depende da infraestrutura de nuvem escolhida pela equipe.

## Incidente simulado (Sprint 2)

Execução completa, com MTTD/MTTR reais medidos via Prometheus, em
`docs/incidente-simulado.md` — indisponibilidade do `accounts-api` (MTTD
40,2s, MTTR 10,1s, sem perda de dado) e um segundo cenário de pico de
autenticação maliciosa, desenhado e com script pronto para reprodução.

## Backlog de casos de teste ofensivo (Sprint 2 — "ANALISAR")

Categorias de teste a projetar e documentar (sem payloads prontos aqui —
cada caso deve ser desenhado, executado e registrado como evidência dentro
do laboratório autorizado da equipe):

- Força bruta / credential stuffing contra `/api/auth/login` (o
  `load-generator` já gera uma taxa-base de falhas; o teste real deve
  aumentar essa taxa de forma controlada e observar o alerta
  `PicoDeAutenticacoesMalsucedidas` disparar).
- Tentativa de acesso a conta de terceiro via manipulação de parâmetros
  (validar que `/balance/me` realmente não vaza dados de outra conta).
- Indisponibilidade proposital de um serviço (`docker stop` em
  `accounts-api`, por exemplo) para validar o alerta `ServicoIndisponivel`
  e medir MTTD/MTTR manualmente.
- Envio de payloads malformados/extremos nos endpoints de transferência e
  pagamento (validação de entrada).

## Referências

NIST CSF 2.0 · ISO/IEC 27001:2022 · ISO 31000:2018 · NIST SP 800-61 Rev.3 · COBIT 2019
