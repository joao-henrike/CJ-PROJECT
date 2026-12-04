# Consolidação CJ-PROJECT — R01 a R12

Atualização de 03/12/2026. Estado de evidência, não certificação geral. Todas as novas verificações desta rodada aguardam execução local.

| Rodada | Estado | Evidência ou próximo aceite |
|---|---|---|
| R01 — Inventário | Homologada no escopo histórico | Auditoria inicial, diferenças locais identificadas. |
| R02 — Preservação | Homologada no escopo histórico | Checkpoint Git e integridade, preservação das alterações. |
| R03 — Laboratório | Homologada no escopo histórico | Laboratório independente e serviços saudáveis. |
| R04 — Testes de negócio | Homologada no escopo histórico | Pix, PQC, MFA, cartões, agendamentos, RBAC e escala em laboratório. |
| R05 — Runtime | Homologada estruturalmente | Grafana persistente, imagem Expo e Metro local; navegador e dispositivo não certificados. |
| R06 — Observabilidade | Em aceite final | 25/25 auditoria, 8/8 funcional, 109/109 consultas classificadas, 19 regras, ingestão e alertas comprovados; visual e reinicialização pendentes. |
| R07 — Recuperação | Em aceite final | Bancos, 8 volumes, 4 boots, 11 arquivos privados, 3 usuários de serviço, 22 arquivos reimportados e núcleo recuperado; cópia independente, TLS restaurado e stack integral pendentes. |
| R08 — Mobile | Implementação em paralelo | Exportação Web/Android e prebuild isolados adicionados; APK/AAB, toolchain SDK/JDK/Gradle e dispositivo NFC ainda pendentes. |
| R09 — Documentação | Implementação em paralelo | Inventário candidato regenerável em container, relatório versionado; revisar diferenças e publicar os documentos gerados. |
| R10 — Instalação/CI | Implementação em paralelo | Gate estático containerizado, configuração de instalação no ensaio de portabilidade, CI existente; falta homologar novo build, inicializador integral e execução CI. |
| R11 — Publicação | Implementação em paralelo | Pré-auditoria privada de arquivos, divergências e commits locais; reconciliação, scanner de conteúdo/histórico e revisão de publicação pendentes. |
| R12 — Clone limpo | Ensaio implementado | portabilidade da referência remota explicitamente selecionada; build e teste da stack completa em ambiente independente pendentes. |

Progresso estrutural histórico: 5/12 rodadas (41,67%). Não contar publicação de scripts como aprovação em runtime. O avanço das implementações R08–R12 não remove as portas de aceite R06/R07.

## R08 — Mobile

```bash
bash scripts/cjbank.sh mobile-check cjbank-mobile-consolidation:local
bash scripts/cjbank.sh mobile-bundles
bash scripts/cjbank.sh mobile-native-plan
```

Os dois últimos comandos comparam os arquivos Mobile versionados da árvore atual com a imagem e executam em container sem rede, usando uma origem HTTPS de teste. Os resultados e hashes permanecem em `.git/cjbank-ops/mobile-*`. Se a imagem divergir, revisar as mudanças locais antes de reconstruir com `mobile-build`. O prebuild depende de template Expo disponível offline; se faltar, provisionar de forma explícita. O Android gerado e seu toolchain.json servem para determinar as versões reais do SDK/JDK/Gradle. Bundle JS/Hermes não é APK. Não instalar SDK no host nem trocar NFC por stub nativo. Validação física somente em etiqueta e conta fictícias.

## R09 — Documentação

```bash
bash scripts/cjbank.sh docs-inventory-plan
```

Gera duas versões candidatas na área privada sem sobrescrever README ou inventário. REVIEW (código 2) indica inventário desatualizado. Revisar diferenças, incorporar somente os arquivos de documentação aprovados e regenerar novamente depois de novos caminhos rastreados. Wiki e documentação gerada não devem expor dados privados.

## R10 — Instalação/CI

```bash
bash scripts/cjbank.sh consolidation-ci
bash scripts/cjbank.sh backend-build
```

Sintaxe Bash, AST Python, contratos frontend/Mobile, autoscaler e Grafana, mais a suíte backend em banco descartável. A segunda etapa pode provisionar dependências. O ensaio de portabilidade verifica o modelo Compose completo; não executar install-build contra instalação existente.

## R11 — Publicação

```bash
bash scripts/cjbank.sh release-plan
```

Apenas inventário de caminhos e divergências em relatório privado. Não faz push, commit, add ou stash. Código 2 significa que a revisão humana permanece necessária. A checagem de nomes proibidos não substitui scanner de segredos de conteúdo e histórico. Nunca publicar .env, CA privada, dumps, backups ou artefatos gerados.

## R12 — Referência publicada

```bash
git fetch origin refs/heads/engineering/consolidacao-portabilidade:refs/remotes/origin/engineering/consolidacao-portabilidade
bash scripts/cjbank.sh portability-rehearse --confirm --build --ref-published
```

O ensaio usa checkout limpo do commit da branch remota obtida, modelo Compose resolvido e build/teste do núcleo isolado. Não representa recuperação integral da stack. Executar após revisão da publicação R11; a referência publicada pode não incluir as alterações locais do operador.

## Portas R06/R07

Consultar [encerramento R06/R07](encerramento-r06-r07.md). Não apagar a instalação principal. O backup criptografado local ainda precisa ser copiado para armazenamento fisicamente independente. Os testes de recuperação isolados não substituem a prova completa de reinstalação.
