# Encerramento R06 / R07 — CJ-PROJECT

## Escopo

Ambiente acadêmico local, HTTPS/PQC, sem publicação WAN. Nenhum comando de recuperação desta rodada substitui dados da instalação ativa. Não publicar .env, CA privada, credenciais, dumps, arquivos JSONL ou backups no GitHub. Não executar prune, down -v, --remove-orphans ou escala automática na instalação principal.

## Evidências anteriores (instalação atual, não clone limpo)

- Observabilidade: 25 PASS, 0 FAIL, 0 REVIEW; 24 targets/17 jobs, 33 identidades, 17 regras saudáveis, 4/4 avaliações dry-run.
- Grafana/Zabbix: 8 PASS, 0 FAIL; 9 dashboards/109 painéis com IDs e títulos correspondentes; 57 itens MariaDB habilitados e suportados, ping recente.
- MariaDB/PostgreSQL: backup lógico, SHA-256, restauração isolada, sete invariantes do ledger e inventário de tabelas/índices.
- Oito volumes de monitoramento: cópia consistente, verificação e restauração em volumes descartáveis.
- Configuração privada: 11 arquivos, AES-256-GCM/Scrypt, descriptografia autenticada e restauração tmpfs com UID/GID/modos e certificados.
- Três volumes anônimos migrados; originais preservados. PGDATA do inicializador vazio, tmpfs aplicado apenas em recriação planejada.

## R06 — testes de fechamento

1. `bash scripts/cjbank.sh obs-freshness-plan` valida a configuração e fixtures no promtool; exige a regra CPU baseada na identidade presente na cópia local.
2. `bash scripts/cjbank.sh obs-freshness-activate --confirm` recria apenas Prometheus com seu volume preservado, testa regras e tenta retornar à configuração anterior em caso de falha. Não execute junto com outras operações de manutenção.
3. `bash scripts/cjbank.sh obs-alert-delivery --confirm` envia um alerta diagnóstico único ao Alertmanager e verifica firing/resolved persistidos no MITRE. Não altera regras de produção nem dispara notificações externas; falha se a configuração ativa não for a esperada. Os registros diagnósticos permanecem na auditoria.
4. `bash scripts/cjbank.sh obs-panel-queries` consulta Prometheus e Loki nos últimos 15 minutos com todas as réplicas. Distingue DATA/ZERO/NO_DATA/REVIEW/FAIL; código 2 indica ausência de dados ou revisão, não aprovação integral. Não certifica renderização nem todas as transformações Grafana.
5. `bash scripts/cjbank.sh autoscale-worker-start --confirm` inicia worker persistente, sem socket Docker, sem segredos e sem aplicar escala. Em terminal separado, `bash scripts/cjbank.sh autoscale-feed-watch --confirm` renova somente inventário sanitizado por meio de CLI Docker e consulta local da capacidade MariaDB. Todo cálculo e publicação ocorre no container. O feeder ainda é orquestração foreground; não é autoscaler totalmente autônomo.
6. `bash scripts/cjbank.sh autoscale-worker-status` deve mostrar capturas distintas confirmadas pelo Prometheus. Não execute autoscale-publish ou outro publicador concorrente enquanto o worker estiver ativo.
7. `bash scripts/cjbank.sh obs-live-check`, `obs-audit`, `obs-functional` e `loki-probe` devem passar após convergência. Contagem de containers pode aumentar com worker; exigir paridade real, não número fixo. Devem aparecer as duas novas regras saudáveis.
8. Abra os nove dashboards no Grafana loopback e verifique renderização, intervalos, legendas, unidades e diferenças entre zero e ausência de dados. Registrar falhas reais sem inventar métricas.

Para parar somente o worker: `bash scripts/cjbank.sh autoscale-worker-stop --confirm`; encerre o feeder com Ctrl+C. Sem feeder, snapshots expiram e devem alertar; não são renovados artificialmente. A publicação original dry-run pode ser retomada depois de parar o worker.

## R07 — testes de fechamento

Usar os caminhos impressos pelos comandos originais, não placeholders. Não é preciso gerar novos dumps apenas para repetir testes.

- `restore-roles-check PASTA_SQL`: restaura dumps em bancos descartáveis sem rede; compara metadados/grants dos dois usuários MariaDB e flags/membership do exporter PostgreSQL, recriados via scripts versionados e credenciais descartáveis. Não exporta hashes. Divergência exige revisão. Não certifica roles/globals arbitrários, ownership completo, ACLs adicionais ou recuperação ponto-a-ponto.
- `volumes-boot-check PASTA_MONITOR`: valida arquivos e sobe, sequencialmente, Grafana, Prometheus, Loki e Alertmanager em volumes descartáveis, sem portas publicadas, com imagens ativas locais. Checa banco Grafana, readiness e dados históricos aplicáveis. Não certifica boot integrado de Zabbix/Alloy/MITRE ou todas as funcionalidades.
- `private-restore-check PASTA_PRIVADA`: restauração tmpfs, não altera a configuração ativa.
- `recovery-export --confirm DESTINO PASTA_SQL PASTA_MONITOR PASTA_PRIVADA`: destino existente em outro filesystem, idealmente disco externo de propriedade do operador. Cria cápsula streaming AES-256-GCM com Scrypt, verifica três manifestos e hash final. A senha da cápsula e a do bundle privado interno devem ser preservadas separadamente. Não há transferência externa automática; confirmar independência física do dispositivo.
- `recovery-capsule-check ARQUIVO`: verifica autenticação e hashes da cápsula.
- `recovery-capsule-unpack --confirm ARQUIVO [IMAGEM]`: autentica antes de extrair e autentica novamente na extração, cria somente três novos diretórios privados de backup. Os dumps reconstruídos são sensíveis e permanecem fora do Git. Não reidrata o ambiente ativo. Em clone novo sem auth-service ativo, utilizar imagem local confiável construída de apps/backend/auth-service/Dockerfile, contendo cryptography; dependências e imagens exigem provisionamento.

A cápsula não sincroniza os pontos temporais dos backups, não inclui todo o estado do Docker ou sistema operacional, nem substitui publicação do código fonte. Necessita homologar extração, boot de stack integral limpa, restauração das configurações, ownership/ACLs e RPO/RTO. Não apagar o projeto até a certificação final e cópia independente verificada.

## Critérios de encerramento

R06: regras novas testadas e ativas; entrega diagnóstica comprovada; resultados de consulta e renderização revisados; worker e feeder observados em ciclos distintos; auditoria repetida. Persistência sem feeder exige uma fonte confiável de inventário Docker com privilégios mínimos, ainda não implementada. O teste diagnóstico direto Alertmanager não certifica todo o caminho Prometheus -> Alertmanager.

R07: roles conhecidas comparadas; restauração de arquivos e boot isolado comprovados; cápsula criada em dispositivo independente, verificada e reimportada; procedimentos documentados; recuperação funcional completa e roles/ACLs adicionais explicitamente tratadas. Não emitir PASS de recuperação integral somente com prontidão de containers.

R08 permanece bloqueada até a revisão e aceite das lacunas de R06/R07. Nenhuma implementação nova deve ser considerada homologada antes dos resultados locais.

## Rodada consolidada de homologação

A entrega diagnóstica direta Alertmanager → MITRE passou no ambiente local, com firing e resolved. A cápsula local também passou: 22 arquivos autenticados, três conjuntos reimportados. Não é necessário repetir a geração da cápsula.

Antes do comando consolidado, encerre o feeder foreground com Ctrl+C. O novo timer systemd do usuário é apenas uma fronteira de orquestração Docker CLI, criada a partir de scripts do projeto. Não recebe segredos, não executa Python no host, não monta socket Docker em containers, não altera linger nem instala pacotes. Depende de gerenciador systemd do usuário ativo. Para operação absolutamente sem systemd, mantenha o feeder foreground.

```bash
bash scripts/cjbank.sh r06-r07-finalize --confirm CAPSULA SQL:MONITOR:PRIVATE TOKEN_IMPORTADO [DESTINO]
```

O comando verifica a cápsula já existente, compara os arquivos reimportados, testa o core de APIs sobre o dump reimportado em lab descartável, prepara e testa um patch local de autenticação baseado na imagem ativa, preserva rollback e recria somente auth-service se necessário. Depois agenda o feeder, verifica dois snapshots distintos, executa um Prometheus diagnóstico temporário para testar firing/resolved até MITRE, repete as auditorias e testa consultas dos painéis. A recriação de auth pode causar indisponibilidade breve. O build do patch não instala dependências e depende das imagens locais e do builder Docker.

Relatório privado: `.git/cjbank-ops/closing-r06-r07-*/results.tsv`. Código 0: todos os critérios executados aprovados sem lacunas; 1: falha; 2: revisão ou bloqueio. Os itens ainda dependentes de ações manuais são explicitamente registrados, por isso não se espera código 0 enquanto permanecerem lacunas. Não compartilhar logs que possam conter dados privados.

Quando existir um dispositivo externo montado:

```bash
bash scripts/cjbank.sh recovery-capsule-copy --confirm CAPSULA DIRETORIO_MONTADO
```

A cópia preserva os bytes cifrados e verifica SHA-256, sem criar nova cápsula ou pedir novamente as senhas. O operador deve confirmar que o dispositivo é fisicamente independente.

O boot de core usa MariaDB restaurado, imagens locais e credenciais sintéticas, em redes internas e armazenamento tmpfs. Não restaura autenticação de usuários históricos, chaves PQC originais, TLS privado ou toda a observabilidade em uma única stack. O teste Prometheus usa uma regra diagnóstica isolada e não modifica as regras do Prometheus principal. A aprovação visual, recuperação integral com credenciais originais, ACLs/roles adicionais e clone limpo continuam exigindo homologação específica. Não tratar NO_DATA de razão/latência sem eventos como zero.

## Evidências posteriores à rodada consolidada — estado homologado localmente

Resultados informados pelo operador em 03–04/12/2026 (não são execução de CI nem certificação de clone limpo):

- Relatório consolidado: 11 PASS, 0 FAIL, 1 REVIEW, 4 BLOCKED.
- Núcleo bancário restaurado: oito serviços saudáveis, quatro respostas HTTP 200 e sete invariantes do ledger sem inconsistências antes e depois do boot.
- Imagem de autenticação corrigida: teste do candidato e exposição dos dois contadores nas duas réplicas ativas aprovados, imagem anterior preservada.
- Timer de usuário ativo: duas capturas distintas confirmadas pelo Prometheus, sem terminal foreground.
- Caminho de alerta diagnóstico Prometheus temporário → Alertmanager → MITRE aprovado para firing e resolved.
- Auditoria integrada 25/25, 24 targets UP, 19 regras saudáveis, 34/34 identidades, quatro avaliações dry-run; auditoria funcional 8/8, nove dashboards e 109 painéis correspondentes, 57 itens MariaDB habilitados e suportados.
- Três conjuntos reimportados com 22/22 arquivos idênticos aos originais; os quatro serviços de monitoramento testados em boot isolado passaram.
- Reteste posterior de consultas: DATA=67, ZERO=32, NO_EVENTS=8, NO_MATCH=2, NO_DATA=0, REVIEW=0, FAIL=0. As duas réplicas accounts-api emitiram marcadores diagnósticos de nível info e ambos foram localizados no Loki pelo seletor e parser esperados. Nenhum erro real de assinatura foi provocado.

### Revalidação sem nova implantação

```bash
bash scripts/cjbank.sh autoscale-feed-timer-status &&
bash scripts/cjbank.sh obs-live-check &&
bash scripts/cjbank.sh obs-audit &&
bash scripts/cjbank.sh obs-functional &&
bash scripts/cjbank.sh obs-pqc-log-check --confirm &&
bash scripts/cjbank.sh obs-panel-queries
```

O teste de logs grava marcadores explicitamente diagnósticos. Sua evidência é limitada à janela observada; em nova janela ociosa, ausência de registros da fonte pode exigir repetir o diagnóstico, sem fabricar eventos de erro. O resultado não certifica renderização visual.

### Portas de aceite restantes

| Porta | Evidência necessária |
|---|---|
| R06 visual | Inspecionar os nove dashboards no navegador, sem erros de carregamento; registrar resultados dos painéis e distinguir vazio legítimo de erro. |
| R06 reinicialização | Após reinicialização planejada e início da sessão do usuário, confirmar timer ativo, dois novos snapshots e auditoria integrada. Não afirmar operação antes do login nem habilitar linger automaticamente. |
| R07 cópia independente | Copiar cápsula cifrada já existente e manifesto para outro dispositivo físico, verificar bytes/hash e confirmar independência. |
| R07 recuperação integral | Ensaio separado de clone limpo e recuperação da stack completa, incluindo TLS e configurações privadas originais, dependências/imagens, roles e ACLs aplicáveis e RPO/RTO. Os ensaios parciais aprovados não substituem essa prova. |

Não é necessário repetir os backups, o deploy de autenticação ou o restore do núcleo somente por causa destas portas. Não desinstalar a instalação existente. O código e a documentação podem ser versionados; segredos e backups não devem ser enviados ao GitHub. R06 aprovada no escopo automatizado, R07 aprovada nos ensaios parciais; certificação integral permanece aberta.
