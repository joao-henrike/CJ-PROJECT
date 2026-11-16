# Evidence — evidências de operação, testes e incidentes

> Esta pasta é mantida no Git por `.gitkeep` e **não é repositório para dumps, credenciais, dados pessoais, tokens, CA privada ou gravações brutas de usuários**. Os logs operacionais históricos não demonstram que os mesmos resultados são válidos no último commit.

## Registro mínimo de evidência

| Campo | Conteúdo esperado |
| --- | --- |
| ID e cenário | Ex.: TLS-local-001, serviço/frontend HTTP500, Grafana-NoData |
| Data/hora | Timestamp com timezone |
| Fonte | Arquivo, comando, dashboard ou endpoint, com autorização |
| Revisão | Commit SHA da `main`, versão Docker/Compose e perfil |
| Ambiente | Host de laboratório, nomes do projeto/serviço, sem credenciais |
| Esperado vs observado | HTTP, status, query, health ou teste de negócio fictício |
| Resultado | PASS, FAIL, WARN ou SKIP (SKIP **não** é sucesso) |
| Hipótese/causa | Diferenciar suspeita de causa confirmada por evidência |
| Próxima ação | Correção, reteste, rollback e responsável |

## Coleta e segurança

Conferir [Runbook de validação](../docs/runbooks/VALIDACAO_TESTES.md), [Runbook de observabilidade](../docs/runbooks/OBSERVABILIDADE.md), [Playbook de incidentes](../docs/playbooks/INCIDENTE_SEGURANCA.md). Antes de reiniciar containers ou alterar rede/banco, preservar logs relevantes, horários e integridade. Retenção declarada: Loki 168h; Prometheus 15d; eventuais saídas JSONL MITRE exigem política própria.

**Não comitar** `infra/.env`, `.local-ca`, backups SQL, tokens JWT/TOTP, prints de painel com dados pessoais, `docker inspect` integral, headers Authorization ou códigos NFC de teste que contenham identificadores. Use armazenamento de evidências com acesso restrito quando necessário.

## Limite

Um `HTTP 200` ou `Running` isolado comprova somente aquele sinal. Para comprovar transferência fictícia, comparar debit/credit, ledger, idempotência, transação SQL, consistência e observabilidade em [validação ponta a ponta](../docs/runbooks/VALIDACAO_PONTA_A_PONTA.md).
