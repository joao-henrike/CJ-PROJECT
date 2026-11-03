# Registro de validação local — 29/10/2026

> **Documentação técnica consolidada (03/11/2026):** [índice atualizado, diagramas Draw.io, operação, serviços, segurança e validação](../docs/README.md). Este guia histórico/especializado permanece disponível e foi preservado.

## Contexto

Este documento registra os resultados locais compartilhados durante a consolidação da branch `TESTE2` na `main` do CJ-PROJECT.

- **Repositório:** `joao-henrike/CJ-PROJECT`
- **Branch publicada:** `main`
- **Commit de código avaliado:** `9c98c6ad8d6e8c1d7290dcdcd26d89661c402129`
- **Branch de origem preservada:** `TESTE2`, sincronizada com o mesmo SHA no momento da publicação.
- **Banco transacional:** MariaDB 11.4.
- **PostgreSQL:** permanece no Compose somente para histórico/configuração do Zabbix.

Os resultados abaixo são do ambiente local em 29/10/2026. Não significam que todos os checks do GitHub Actions estejam aprovados; consulte a aba Actions para o resultado do commit.

## Resumo das execuções

| Verificação | Resultado informado | Observações |
|---|---:|---|
| Backend — common | 75 passed, 2 skipped | Biblioteca compartilhada |
| Backend — auth-service | 121 passed, 2 warnings | Nenhuma falha reportada |
| Backend — accounts-api | 140 passed, 1 warning | Nenhuma falha reportada |
| Backend — payments-service | 32 passed, 1 warning | Nenhuma falha reportada |
| Preflight MariaDB | PASS | Driver `asyncmy`, conexão autenticada e `SELECT 1` |
| `scripts/test-firewall.sh` | PASS | Borda, métodos, recursos privados e CORS |
| `scripts/test-network.sh` | PASS | IPAM, isolamento, DNS, HTTP, rotas e Prometheus |
| `scripts/validate-extreme.sh` | 24 PASS / 0 FAIL / 0 WARN / 2 SKIP | JSX e Ruff foram omitidos no host |
| Roteiro E2E complementar CJ Bank | 59 PASS / 0 FAIL | Fluxo funcional com dados temporários |

A soma da suíte backend foi **368 testes aprovados e 2 ignorados**. As quatro warnings informadas pelo pytest não foram falhas. Os dois skips do validador extremo foram:
1. Análise de JSX de `apps/mobile/App.js`: o `node --check` do host não interpreta JSX sem Expo/Babel.
2. Ruff indisponível no host: a análise Ruff não foi executada localmente.

## O que foi coberto

### Backend / MariaDB

O ambiente de teste temporário foi inicializado com os scripts versionados em `db/mariadb`. O preflight confirmou conexão por `asyncmy` e execução de `SELECT 1`. Os conjuntos unitários e de integração dos serviços common, auth, accounts e payments foram executados contra o banco de teste descartável; o ambiente temporário foi encerrado e limpo depois da execução.

### Firewall e redes

- Health do firewall e resposta HTTP da aplicação.
- Restrições de métodos HTTP, bloqueio de métricas/arquivos privados e rotas internas.
- CORS para as origens locais de desenvolvimento Expo e rejeição de origem arbitrária.
- Sub-redes e gateways IPAM esperados.
- Redes internas `client_net`, `data_net` e `zabbix_net`.
- Separação entre gateway, serviços de negócio, MariaDB e plano de controle do Zabbix.
- Resolução de nomes, endpoints dos serviços, rotas públicas e targets do Prometheus.

### Roteiro E2E complementar informado no terminal

A execução adicional reportada com **59 PASS e 0 FAIL** percorreu páginas/recursos do frontend pela entrada HTTP, health/roteamento, cadastro e login, persistência e saldo em MariaDB, transferência entre duas contas de teste, idempotência, ledger, comprovante, cenário de pagamento recusado por saldo insuficiente, CRUD Pix e rejeição de token inválido.

O roteiro usou contas temporárias e não usou cliente seed como origem de transação. Os registros pertencentes às contas temporárias foram removidos ao final.

### Script E2E versionado

A branch `main` contém também `scripts/validate-e2e.sh`. O script verifica, de forma reproduzível, páginas e recursos HTML estáticos, health e roteamento, cadastro/login de usuário temporário, persistência direta no MariaDB, recusa de pagamento por saldo insuficiente, CRUD de chave Pix e rejeição de JWT inválido. Ele limpa somente os dados relacionados ao usuário temporário criado.

Para executá-lo, a stack deve estar no ar e `infra/.env` configurado:

```bash
bash scripts/validate-e2e.sh
```

O log é gravado em `/tmp/cj-bank-e2e-<data-hora>.log` por padrão. O destino pode ser alterado com a variável `REPORT`, e a URL da borda com `BASE_URL`.

## Limites e testes que ainda faltam

Os resultados acima não devem ser interpretados como validação completa de produção. Permanecem fora do escopo do roteiro E2E local descrito:

- Caminho de pagamento de conta bem-sucedido; foi exercitada a rejeição por saldo insuficiente.
- Teste E2E de autorização de comprovante entre titulares distintos.
- Estresse/concor­rência de transferência ponta a ponta com múltiplos clientes simultâneos.
- Interação real com navegador automatizado; a validação HTTP verifica páginas e recursos, não cliques e fluxos completos em browser.
- Teste em dispositivo Android/iOS físico e NFC em hardware; testes de lógica mobile e builds/bundles da CI não substituem essa verificação.
- Pentest independente, auditoria formal ou certificação.

Alguns desses assuntos têm cobertura unitária ou de integração no backend, mas não foram validados como fluxo E2E no roteiro descrito.

## Repetição recomendada

Na raiz do clone, com Docker/Compose configurado:

```bash
bash scripts/test-firewall.sh
bash scripts/test-network.sh
bash scripts/validate-e2e.sh
bash scripts/validate-extreme.sh
node scripts/test-frontend-integration.cjs
node --test apps/mobile/test/*.test.cjs

docker compose -f infra/docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from backend-tests
docker compose -f infra/docker-compose.test.yml down -v
```

O `down -v` é para o projeto de teste efêmero `infra/docker-compose.test.yml`; não execute `down -v` na stack de demonstração se precisar preservar o banco e os volumes de observabilidade.

Para a CI, abra **GitHub → Actions**, selecione a execução correspondente ao SHA e confira o resultado de cada job. O workflow configurado não é, por si só, prova de que uma execução específica passou.

## Arquivos de log do ambiente que executou os testes

Os relatórios locais foram gerados fora do repositório, em `/tmp`, no host de execução:

- `/tmp/cj-project-validation-20261029-194416.log`
- `/tmp/cj-bank-e2e-20261029_202510.log`

Esses arquivos não são versionados por este commit; os resultados relevantes foram resumidos neste documento.
