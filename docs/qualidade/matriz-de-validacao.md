# CJ Bank — matriz de validação e rastreabilidade

> **Base histórica:** análise estática de 03/11/2026 e resultados de 29/10. **Atualização 14/11/2026:** os logs de execução do operador no Debian comprovam TLS/cadeia/hostname e HTTP 200 para o domínio local `cjbank.com`; a documentação foi atualizada com essas evidências, sem alegar que toda a CI ou a UI interativa foi testada.

## Nova matriz: validações do HTTPS local (14/11/2026)

| Verificação | Como reproduzir | Evidência/estado |
| --- | --- | --- |
| `cjbank.com` é local | `getent ahostsv4 cjbank.com`, `/etc/hosts` | Script usa `127.0.0.1`; mapeamento foi suficiente para requisições locais confirmadas |
| Certificado assinado e SAN correto | `openssl verify -CAfile infra/.local-ca/ca.crt -verify_hostname cjbank.com infra/.local-ca/server.crt` | **PASS** reportado pelo operador (`infra/.local-ca/server.crt: OK`) |
| CA do Debian | `openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt -verify_hostname cjbank.com infra/.local-ca/server.crt` | CA do host **confirmada** após instalação/rebuild; hostname também validado localmente |
| TLS servido realmente pelo Nginx | `curl --noproxy '*' -I https://cjbank.com` | **HTTP 200, sem `--cacert` nem `-k`** |
| Landing page | `curl --noproxy '*' -f https://cjbank.com/` | **HTTP 200** |
| Login HTML | `curl --noproxy '*' -f https://cjbank.com/login.html` | **HTTP 200**; POST de login ainda não testado nesta URL |
| Auth health | `curl --noproxy '*' -f https://cjbank.com/api/auth/health` | **HTTP 200** |
| Accounts health | `curl --noproxy '*' -f https://cjbank.com/api/accounts/health` | **HTTP 200** |
| Payments health | `curl --noproxy '*' -f https://cjbank.com/api/payments/health` | **HTTP 200** |
| Perfil Firefox / login / dashboard real | Abrir `https://cjbank.com` no Firefox, `F12 → Rede`, usar conta fictícia | **PENDENTE** (comprovação de `curl` não equivale à UI) |
| Borda somente loopback | `docker compose --profile https ... config --format json` e `ss -ltnp` | Definido nos scripts/overlays para `127.0.0.1:443`; conferir continuamente no host |
| Zabbix bootstrap (host) | `docker logs cj-project-main-local-zabbix-bootstrap-1` | **PASS local** (host e usuário de leitura preparados); correção `host.update` ainda não integrada ao `main` consultado |
| Cabeçalhos X-Content-Type/Frame/Referrer | `curl -sSI https://cjbank.com/` | **PRESENTES, COM DUPLICAÇÃO**; correção pendente |
| Renovação agendada, mobile/NFC, HA/restore, pentest | Roteiros específicos | **NÃO COMPROVADOS** |

**Sequência reproduzível sem desabilitar TLS:** `bash scripts/up-cjbank-local.sh` e os testes completos descritos em [HTTPS_LOCAL_CJBANK.md](../HTTPS_LOCAL_CJBANK.md). **Não** substituir esse roteiro por `curl -k`, `openssl x509 -checkhost` isolado ou apenas health do TLS-edge.

## Matriz por fonte e objetivo

| Área | Fontes | Verificação implementada/proposta | Status documental |
| --- | --- | --- | --- |
| Sintaxe Compose/rede | `infra/docker-compose*.yml` | `docker compose config`, `scripts/test-network.sh` | Script presente; reexecutar |
| Borda e roteamento | `apps/firewall/nginx.conf`, `apps/gateway/nginx.conf` | `scripts/test-firewall.sh` e HTTP smoke | Script presente; reexecutar |
| Contratos frontend ↔ APIs | `apps/frontend/`, `scripts/test-frontend-integration.cjs` | integração de JS, rotas e status | CI declara teste; reexecutar |
| Conta, transferências, Pix, cartões | `apps/backend/accounts-api/`, `db/mariadb/` | pytest unitário e integrado com MariaDB temporário | Testes presentes; reexecutar |
| Autenticação / sessões | `apps/backend/auth-service/` | pytest e conexão SQL real | Testes presentes; reexecutar |
| Pagamentos | `apps/backend/payments-service/` | pytest e proxy interno | Testes presentes; reexecutar |
| Mobile | `apps/mobile/test/`, `apps/mobile/package.json` | lógica NFC/valores e build Expo | Testes e build declarados; dispositivo físico não comprovado |
| Observabilidade | `monitoring/`, `logging/` | Prometheus rules/targets, Zabbix bootstrap, Loki/Alloy | Teste de rede/stack; verificar individualmente réplicas |
| Dependências | `.github/workflows/ci.yml`, `requirements*.txt`, `package-lock.json` | auditoria pip/mobile/Node | Job falhou na consulta recente |
| Imagens backend | Dockerfiles FastAPI | builds separados das três imagens | Job falhou na consulta recente |
| Recuperação | volumes MariaDB/Zabbix | restaurar dump em banco isolado | Sem evidência de teste de restauração |
| Escala / falhas | autoscaler, standby, múltiplas réplicas | degradar instâncias e observar | Não comprovado por scripts estáticos |

## Resultados que a documentação preexistente registra

No relatório histórico de **29/10/2026**, commit `9c98c6ad8d6e8c1d7290dcdcd26d89661c402129`:
- Backend: common 75 passed / 2 skipped; auth 121 passed; accounts 140 passed; payments 32 passed (**368 passed**, 2 skipped).
- Preflight `asyncmy SELECT 1` no MariaDB.
- `scripts/test-firewall.sh` e `scripts/test-network.sh` reportados PASS.
- `scripts/validate-extreme.sh`: 24 PASS, 0 FAIL, 0 WARN, 2 SKIP.
- Roteiro E2E complementar: 59 PASS, 0 FAIL.

Esses números são registros daquela execução, **não** uma execução nossa ou garantia para novos commits/hosts. Fonte: `docs/validation-2026-10-29.md`.

## Situação do GitHub Actions — histórico 03/11/2026

Este parágrafo foi escrito em 03/11/2026 e **não** é uma afirmação sobre o último workflow da `main` em 14/11. Consulte [Actions](https://github.com/joao-henrike/CJ-PROJECT/actions) para o estado do commit usado.

Na consulta de 03/11/2026, a execução da `main` iniciada em **31/10/2026** para o commit `c011180d9d60ab47da0670c5c74f0d82356f9532`, [run 41249817177](https://github.com/joao-henrike/CJ-PROJECT/actions/runs/41249817177), concluiu **failure**. Os três jobs falharam: `Audit backend dependencies`, `test`, `Build backend runtime images`. Os logs específicos dos steps não foram obtidos nesta inspeção; a causa **não está diagnosticada**. A PR de descoberta de réplicas [#31](https://github.com/joao-henrike/CJ-PROJECT/pull/31) estava aberta na consulta, portanto não faz parte da topologia vigente da `main`.

## Atualização — integração Grafana (03/11/2026)

O [workflow 41727803049](https://github.com/joao-henrike/CJ-PROJECT/actions/runs/41727803049), executado na `main` em 03/11/2026, confirmou no **job isolado** `Validate Grafana dashboard auto-import` a importação via API do Grafana 13 de **3 dashboards e 27 painéis**, com JSONs válidos. A execução geral permaneceu `failure` devido a um teste legado de backend: `test_esquema_do_authorization_nao_e_conferido_como_sempre_foi_no_node`, que esperava HTTP 200 com `Authorization: Token` mas recebeu 401. Não foi corrigido nesta documentação e requer decisão sobre contrato de autenticação. O roteiro de reprodução atualizado está em [instalação e testes](../INSTALLATION_AND_TEST_HISTORY.md).

## Sequência recomendada de comprovação

1. Garantir `docker compose config --quiet` com segredos locais fictícios e imagens construíveis.
2. Executar a suíte pytest contra o projeto MariaDB efêmero, sem apontar para volume transacional de demonstração.
3. Subir stack, comparar `ps` e `health` com réplicas declaradas, testar HTTP e integrações, firewall e rede.
4. Confirmar todos os targets do Prometheus, inclusive **por réplica**, e logs no Loki.
5. Validar Zabbix Agent 2 → MariaDB e Grafana → Zabbix API.
6. Exercitar retries/idempotência, concorrência de transferências e execução de agendamentos com duas réplicas.
7. Simular falha parcial de backend/gateway e conferir degradação / necessidade de comutação manual.
8. Validar backup + restauração em ambiente isolado, sem alterar banco existente.
9. Testar Expo nativo com hardware NFC e instalação real **se** o objetivo incluir mobile.
10. Só após isso anunciar evidência de operação; registrar host, imagem, commit, data e resultado.

## Comandos orientadores

```bash
docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
bash scripts/test-firewall.sh
bash scripts/test-network.sh
bash scripts/smoke-test.sh
bash scripts/validate-e2e.sh
bash scripts/validate-extreme.sh
```

Leia pré-condições dos scripts: alguns pressupõem serviços ativos e/ou dados temporários. Um workflow verde também não substitui inspeção de segurança, restore ou carga.
