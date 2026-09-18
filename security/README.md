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
- O plano de observabilidade (`observability_net`) é uma rede separada do
  plano transacional — só o Prometheus tem uma perna nas duas, pelo motivo
  estritamente necessário de fazer scrape dos serviços do banco.
- `accounts-api` nunca aceita a conta de origem da transferência vinda do
  cliente — ela é sempre derivada do JWT autenticado, e a consulta de saldo
  usa `/balance/me` (não `/balance/:id`) para eliminar qualquer superfície de
  IDOR (não há como um cliente "adivinhar" o id de conta de outro cliente).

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
