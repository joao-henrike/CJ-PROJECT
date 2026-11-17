# CJ-PROJECT — auditoria de documentação e rastreabilidade da main (16/11/2026)

> **Escopo e honestidade:** inspeção estática da árvore Git, configuração, manifests de dependências, principais módulos, scripts e arquivos de observabilidade. Documentamos o que está **declarado** e sua aplicação **prevista** pelo código; **não** executamos a stack Docker, Firefox, SQL, endpoint, CI ou testes nesta rodada. Portanto, este documento não declara o projeto pronto para produção nem todos os comportamentos comprovados.

## 1. Entregas da documentação técnica integral

| Documento | Cobertura |
| --- | --- |
| [Inventário de arquivos da main](inventario-2026-11-16.md) | Todos os 381 blobs no snapshot Git de 16/11/2026, sem truncamento, classificados por pasta, papel, tamanho e SHA; o SHA do próprio inventário representa a versão imediatamente anterior à última regeneração |
| [Versões e dependências](../../referencia/versoes-e-dependencias.md) | Tags de imagens Docker e Dockerfiles, pins Python, manifests npm e **649 entradas** resolvidas em lockfiles, ferramentas CI |
| [Mapa de componentes e configurações](../../referencia/catalogo-de-configuracoes.md) | **23 serviços** do Compose base; redes, volumes, portas, profiles, variáveis, hardening, fluxos, HTTPS, banco, mobile, MITRE e Kubernetes |
| [Endpoints e banco de dados](../../referencia/catalogo-de-apis.md) | **46 decoradores** FastAPI e **16 tabelas** SQL com colunas, restrições, relações e fluxos |
| [Catálogo dos módulos de aplicação](../../referencia/catalogo-de-modulos.md) | **186 arquivos** de código e manifests em backend/frontend/mobile/portal e automação, com funções resumidas |
| [CI, testes e operação](../../qualidade/ci-cd.md) | Jobs da CI, **22 scripts**, pré-requisitos, side effects e testes isolados |
| [Observabilidade detalhada](../../observabilidade/catalogo-de-telemetria.md) | **27 painéis** Grafana, sete alertas Prometheus, sete jobs scrape, templates Zabbix e dez mapeamentos MITRE |
| [Instalação HTTPS em outro PC](../../instalacao/novo-computador.md) | Preparação Debian/Kali, Docker/Compose, host DNS, CA, TLS, branches, segurança e diagnóstico |
| [HTTPS existente](../../instalacao/https-local.md) | Topologia TLS local, evidências históricas, limitações e comandos |
| [Documentos de operação anteriores](../../README.md) | Guia de navegação para contratos, arquitetura, backend, front, mobile, alertas, administração, instalação e segurança |

**O inventário foi completo para a árvore consultada; isso não significa que os 381 arquivos foram lidos linha por linha.** Os arquivos de código periféricos e os dados MITRE volumosos foram catalogados por path/SHA e analisados pelas configurações principais e links de origem. A árvore evolui a cada commit documental: siga o procedimento de regeneração abaixo.

## 2. Critérios e níveis de evidência

- **E1 — verificado no Git**: arquivo, imagem, versão, parâmetro, rota, query ou referência identificada na branch `main`.
- **E2 — inferido da configuração**: quando o Compose ativo incluir o serviço/profiles, aquele recurso deverá ser criado ou conectado, sujeito a dependências e erros de instalação.
- **E3 — histórico de execução**: resultados documentados anteriormente no repositório, vinculados a ambiente/commit/data; não extrapolar para outro PC.
- **E4 — não verificado**: build novo, sucesso CI do último SHA, container saudável, navegador, transação, plugin real carregado, limites de performance e segurança em produção.

É proibido converter E1/E2 automaticamente em E3/E4. A versão em `package-lock.json` não prova que o pacote foi instalado no servidor; e um `HTTP 200` não prova funcionalidade de login.

## 3. Inconsistências, dependências e riscos a tratar

| Prioridade | Área | Fato identificado na main | Verificação/ação necessária |
| --- | --- | --- | --- |
| Alta | Configuração SMS | `SMS_PROVIDER_URL` e `SMS_PROVIDER_TOKEN` são documentadas em `infra/.env.example` e lidas pelo Python, mas não são propagadas por `accounts-api.environment` no Compose base | Injetar com cuidado se SMS for usado; testar erro seguro quando ausentes |
| Alta | MFA encryption key | `MFA_ENCRYPTION_KEY` também não é passada pelo Compose base; código utiliza `JWT_SECRET` como fallback | Decidir chave estável própria, migração sem perder segredos TOTP, testes |
| Alta | Alertmanager/MITRE | `alertmanager.yml` referencia webhook `http://mitre-receiver:8000` e arquivo de token, mas o serviço/mount só aparece no Compose MITRE opcional, que usa rede externa com nome fixo | Validar modo base e overlay, token, health do receiver, política de entrega e rede real |
| Alta | HTTPS em branches antigas | `feat/cj-motion-system-2026-11-13` não possui scripts/overlays TLS e firewall porta 8082 da main | Usar guia por branch; nunca sobrescrever `infra/docker-compose.yml` alterado sem revisão |
| Média | Dashboards Grafana | Dois dashboards no formato `dashboard.grafana.app/v2`, um no schema legado; presença no diretório não prova importação | Testar provisioning/compatibilidade e painéis com dados reais |
| Média | Zabbix | Template MySQL + bootstrap estão ativos por configuração; template PostgreSQL presente mas não ativado no bootstrap | Documentar monitoramento realmente provisionado e validar API/host/items |
| Média | Prometheus | Targets `frontend`, `auth-service`, `accounts-api`, `payments-service` por DNS de serviço; sem Nginx exporter | Testar scraping de réplicas individualmente e cobertura de gateway |
| Média | Auto scaling | `autoscaler` opcional usa socket Docker privilegiado e comanda Compose base, não as sobreposições HTTPS/security | Não ativar sem revisar escopo e efeitos; testar scaling com perfil/overlays ativos |
| Média | Testes de carga e seed | `load-generator` faz chamadas que podem modificar o ledger de demonstração; seeds no SQL | Manter em banco fictício e rotular dados sintéticos |
| Média | Runtime de tecnologias | Alguns nomes de imagens e pacotes usam ranges/tags mutáveis; receiver MITRE não fixa Python deps | Fixar digest/lock onde reprodução estrita é necessária; comprovar versões rodando |
| Média | Kubernetes | Manifests usam `SEU_REGISTRY/*:latest` e referenciam `db-init-scripts` sem manifest correspondente | Não chamar de deploy pronto nem de HA; preparar registry/configmap/ingress real |
| Média | Mobile NFC | Config de Expo e NFC declarada; build/Expo Go/hardware não foram testados nesta auditoria | Build nativo, permissões e ensaio físico no aparelho |
| Média | Domínio | `cjbank.com` redireciona via `/etc/hosts` para `127.0.0.1`; CA privada do lab | Nunca tratar como site público nem abrir porta na Internet por engano |
| Baixa | Documentos existentes | Guias antigos conservam instruções HTTP `localhost:8080` e versões históricas | Direcionar leitores à documentação atual e identificar modo/ano em cada passo |

## 4. Testes de aceitação que ainda faltam

1. **Repositório**: `git status -sb`, `git rev-parse HEAD`, verificar branch main e comparar árvore com inventário.
2. **Compose**: `docker compose version` (2.24+), `config --quiet` dos modos base/HTTPS/security, build e probes dos 23 serviços; não imprimir valores secretos.
3. **TLS**: DNS local, CA, SAN, porta 443, `curl --noproxy '*'` sem `-k`, reinício Firefox, login/dashboard/MFA com dados de laboratório.
4. **Banco**: `SELECT 1`, leitura do esquema e roles sem dump de segredos, migrações quando volume persistente divergir, testes de idempotência/concorrência.
5. **Observabilidade**: targets `UP`, Grafana plugins/datasources/dashboards e consultas retornando dados; logs Docker→Alloy→Loki; triggers Zabbix; webhook MITRE apenas quando overlay completo.
6. **Qualidade**: jobs recentes GitHub Actions por SHA, frontend/motion, npm lock/audit, Python pytest/ruff, smoke/E2E isolado e matriz PASS/FAIL/WARN/SKIP.
7. **Perfis opcionais**: auto scaling sem risco ao host, mobile development build e Kubernetes apenas em ambiente separado configurado.

## 5. Atualização obrigatória quando a main mudar

1. Capturar `git rev-parse HEAD` e `git ls-tree -r -l HEAD` para arquivo/size/SHA e refletir novas/removidas em `INVENTARIO_ARQUIVOS_MAIN.md`.
2. Alterou `infra/docker-compose*.yml`, Dockerfile ou `infra/.env.example`? Rever `MAPA_COMPONENTES_CONFIGURACOES_MAIN.md` e `VERSOES_DEPENDENCIAS_MAIN.md`.
3. Alterou `package*.json`, `requirements*.txt`, GitHub Actions? Refazer o inventário de dependências de forma determinística e validar supply chain/CI.
4. Alterou route, modelos ou SQL? Rever `API_FLUXOS_DADOS_MAIN.md` e checar migration para DB existente.
5. Alterou Prometheus/Grafana/Zabbix/MITRE? Rever `OBSERVABILIDADE_DETALHADA_MAIN.md`, alerts, templates e compatibilidade de importação.
6. Atualizar versões declaradas **somente com fonte explícita no Git**; versões realmente instaladas pedem comandos de inspeção no runtime.
7. Ao publicar evidências: anotar commit, ambiente, data e resultado; omitir `infra/.env`, JWT, tokens, senhas, chaves CA e dados de usuários.

## 6. Definição de pronto (documentação)

Uma área só deve ser rotulada **documentada e validada** após: fonte apontada, versão declarada identificada, config e dependências rastreadas, comandos reproduzíveis, teste recente identificado e limites/riscos descritos. Caso contrário use **documentada a partir do código / validação pendente**. A auditoria atual atinge rastreabilidade ampla, mas não declara validação operacional total.

**Endereço inicial para navegação:** [Centro de documentação](../../README.md) e [README da raiz](../../../README.md).
