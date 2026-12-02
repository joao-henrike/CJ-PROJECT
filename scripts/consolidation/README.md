# Consolidação e portabilidade — CJ Bank

A entrada única é **bash scripts/cjbank.sh**. Este lote é candidato a homologação, não uma certificação de reinstalação. A branch parte da revisão 7495c55; os commits locais posteriores e as alterações Mobile da instalação do usuário não foram substituídos nem importados.

## Primeiro uso

Na raiz do clone, com Docker Engine/Compose e acesso normal ao daemon:

    bash -n scripts/cjbank.sh
    bash scripts/cjbank.sh help
    bash scripts/cjbank.sh doctor
    bash scripts/cjbank.sh lab-prepare
    bash scripts/cjbank.sh static

O modo doctor é inventário, lab-prepare resolve o Compose e cria estado privado em diretório Git do clone, mas não inicia serviços. A lógica Python/Node roda em containers; o host usa Bash/Git/Docker como orquestrador. O auditor existente pode ser invocado pelo modo audit quando estiver disponível no clone. Os arquivos privados em .git não devem ser publicados nem são backup independente.

## Homologação descartável

    bash scripts/cjbank.sh lab-cached

Anote o identificador LAB mostrado no terminal (cjbank-lab-...); use exatamente esse nome nos comandos:

    bash scripts/cjbank.sh lab-check NOME
    bash scripts/cjbank.sh lab-pqc NOME
    bash scripts/cjbank.sh lab-business NOME
    bash scripts/cjbank.sh lab-scale NOME
    bash scripts/cjbank.sh lab-load NOME
    bash scripts/cjbank.sh lab-stop NOME

O laboratório usa exclusivamente dados sintéticos, redes internas dinâmicas, segredos novos, MariaDB tmpfs e nenhuma porta publicada. Os testes de negócio alteram apenas o banco descartável. Parar o banco descarta seu estado tmpfs. A carga é limitada. O Prometheus dedicado coleta métricas reais das réplicas. Não confundir scale-out com benchmark ou autoscaling contínuo do banco principal. O modo lab-build reconstrói imagens a partir do fonte (pode acessar registries); lab-cached reutiliza tags locais e não comprova paridade com o HEAD.

## Recuperação e instalação

    bash scripts/cjbank.sh backup
    bash scripts/cjbank.sh restore-check CAMINHO_PRIVADO_DO_BACKUP

Dumps lógicos de MariaDB e PostgreSQL com hashes; restore em novos containers sem rede. Isso não restaura a stack principal, roles/grants, todos os volumes, certificados ou segredos. Preserve backups fora do clone de forma protegida antes de apagar qualquer instalação.

Em clone novo, sem containers/volumes do mesmo projeto, init-env gera segredos uma única vez; cert-init aceita uma imagem local com Bash/OpenSSL; install-build usa o Compose HTTPS/PQC e faz build explícito. A confiança da CA no navegador/dispositivo é uma configuração do cliente, não algo que o Docker deva impor. SMTP/OAuth/SMS e serviços externos exigem configuração própria. Não execute start --confirm sobre a instalação atual até reconstruir os overlays Grafana/Mobile que existiam apenas em /tmp. stop --confirm para a stack declarada, sem apagar volumes.

## Mobile

    bash scripts/cjbank.sh mobile-check
    bash scripts/cjbank.sh mobile-build
    bash scripts/cjbank.sh mobile-android IMAGEM_LOCAL

mobile-check verifica uma imagem local; mobile-build reconstrói a imagem Expo. mobile-android exige uma imagem Android preparada com JDK, SDK, dependências Expo e cache Gradle compatíveis. Não instala ferramentas no host; execução offline. A imagem Android ainda não foi implementada ou homologada. Não se declara build APK/AAB, NFC físico nem correção das vulnerabilidades até teste real.

## Estado de entrega

- Implementados neste lote: comando central, geração de laboratório, smoke, sete invariantes do ledger, configuração Prometheus isolado, cenários Pix/PQC, MFA, cartões, agendamentos, RBAC, carga e scale-out, testes estáticos, acionamento da suíte backend, backup e restore lógico, inicialização de ambiente e CA, instalação de clone novo, checks/build Expo e entrada para build Android.
- Pendente de execução no ambiente do usuário: todos os novos comandos; nenhum PASS anterior é transferido automaticamente para este commit.
- Pendente de consolidação: dois commits locais, alterações Mobile, auditor e runner locais, overlays Grafana/Mobile, coletor de identidade e autoscaler persistentes sem instalação de runtime no host, auditoria semântica de mocks, evidências por SHA, backup de volumes/segredos, toolchain Android versionada, CI e certificação a partir de clone limpo.

Nunca copie inspect bruto, .env, chaves privadas, tokens ou dumps para o Git. Nenhuma rotina desta entrega deve ser usada sobre dados bancários reais.
