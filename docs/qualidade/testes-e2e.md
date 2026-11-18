# Testes E2E

[Índice da área](README.md) · [Documentação](../README.md)

Valide cadeia HTTPS, frontend, APIs, MariaDB, métricas e logs. Testes mutantes só na stack isolada. [Runbook ponta a ponta](../runbooks/VALIDACAO_PONTA_A_PONTA.md) · [matriz](matriz-de-validacao.md).

## Pix e PQC na instalação HTTPS local

Com a instalação acadêmica local já ativa em modo PQC (scripts/up-pqc.sh), execute:

~~~bash
python3 scripts/test-pix-pqc-live.py --apply
~~~

Cria duas contas sintéticas novas no MariaDB da instalação via fixture administrativa local usando o papel já autorizado da aplicação; não é cadastro público e não testa OTP de cadastro. Senhas aleatórias são mantidas apenas em memória, sem exibir credenciais, tokens, segredos ou seed. Faz login real e dois Pix por chaves aleatórias pela borda HTTPS, validando CA, hostname e oferta exclusiva X25519MLKEM768 em **cada requisição**, sem resolução de DNS público. Obtém chave pública esperada do signer configurado em container local, compara com o endpoint e verifica quatro comprovantes ML-DSA-65 e quatro alterações inválidas. Revoga as sessões criadas ao final; não remove contas/ledger fictícios nem modifica saldos preexistentes. Cada repetição cria duas contas fictícias adicionais. Somente executar em laboratório autorizado, sem acesso público e sem dados/dinheiro reais. Não implica E2EE, TLS híbrido interno, PQC em repouso, login via navegador ou assinatura no commit. Em falha, os registros de teste permanecem para diagnóstico; não repetir cegamente. O comando não sobe/recria serviços.

## Benchmark controlado Pix + PQC na borda local

Com a stack acadêmica e PQC funcionando, somente em host/rede de laboratório autorizados:

~~~bash
python3 scripts/test-pix-pqc-load.py --apply
~~~

Teste finito, sem alvo configurável: usa exclusivamente 127.0.0.1:443, CA/hostname e grupo híbrido TLS do teste E2E. Cria duas contas sintéticas novas (R$ 1.000 e R$ 500 fictícios), login normal e chaves aleatórias. Três etapas de 10, 20 e 40 fluxos, taxa planejada de 1, 2 e 4 fluxos/s, no máximo quatro simultâneos. Cada fluxo realiza Pix de um centavo para a contraparte, consulta comprovante, assinatura e saldo; no máximo 70 Pix/280 requisições medidas, além do preflight, verificação de chave, verificações e revogação. Cada etapa confirma saldos exatos e total, IDs únicos e verifica assinaturas e adulterações fora do intervalo medido. Interrompe escalada após erro ou P95 HTTP > 1000 ms, sem repetir Pix de resultado ambíguo. Mantém ledger fictício e revoga sessões de teste. JSON local privado em /tmp inclui latência por rota P50/P95/P99, vazão observada, erros e amostras pontuais de Docker stats (best effort). Tráfego de fundo do gerador existente e custo de novos handshakes/OpenSSL afetam medições. Não é teste de capacidade máxima, navegador, HA, ou escala automática; não há alteração de limites nem exposição pública. Não executar em ambiente financeiro real.

## Auditoria integrada de capacidade (laboratório local)

~~~bash
python3 scripts/test-system-capacity.py --apply --apply-scale
~~~

Sem --apply-scale, apenas benchmark e decisão dry-run. A suíte agrega o perfil prolongado do teste Pix híbrido (240 Pix em quatro etapas de 20 segundos nominais; taxas de 1, 2, 4 e 5 fluxos/s, até cinco concorrentes), preflight/health de toda a stack, amostras periódicas de CPU/RAM/I/O/rede/PIDs dos containers, RAM/carga/disco do host, métricas reais Prometheus por réplica, probes Grafana/Loki/Alertmanager/Zabbix, consulta somente leitura de status/locks/conexões/cache/índices e EXPLAIN MariaDB, rota manual do gateway standby. Após baseline, testa o controlador real com --service accounts-api e limiar de laboratório de 0,1 RPS/réplica (não é limiar operacional). Usa orçamento de conexões, réplicas saudáveis e scrape real, recusa escala com RAM disponível inferior a 2 GiB, limita a adição a uma réplica (baseline 1–3) e, somente se saúde e descoberta confirmadas, repete exatamente o mesmo benchmark. Volume máximo 480 Pix e 1.920 requisições medidas, além de verificações e coleta. Registros e sessões seguem o comportamento do teste Pix anterior. Réplica adicional permanece; não há scale-in automático, mudança de limites, alteração de índices ou indisponibilidade forçada.

Relatório privado em /tmp/cj-system-capacity-*/report.json e summary.md, logs/JSON por execução. PASS significa baseline, escala controlada, comparação e probes aprovados; PARTIAL significa alguma etapa não confirmada (inclusive dry-run); FAIL é erro. Métricas sem série e falhas de coleta ficam explícitas. Não mede capacidade máxima, não prova HA, DR, navegador/mobile, segurança, desempenho de integrações externas nem funcionamento de todos os dashboards. Rota standby não comprova failover automático. O workload contém Pix, comprovantes, assinatura e saldo; saúde das demais APIs não mede sua capacidade. CPU/RAM/IO são amostras, não máximos garantidos. O perfil prolongado interrompe novos lotes se o host tiver menos de 1 GiB disponível; o perfil curto original continua inalterado. Tráfego de fundo, novas contas, processos OpenSSL e cache podem afetar comparação. Execute somente em instalação acadêmica autorizada com dados fictícios, sem exposição pública.

O resultado também exige telemetria mínima e aumento observado no contador HTTP de cada réplica de accounts-api entre duas coletas. Séries ainda ausentes, reinício de contador, ausência de atividade numa réplica ou falta de recursos são motivos de PARTIAL; não constituem prova de falha no balanceador. Os contadores também incluem tráfego de fundo e não identificam isoladamente o benchmark.

Preflight adicional: a suíte integrada não inicia carga se Prometheus/Loki estiverem indisponíveis, se a consulta `up` não retornar métricas ou se o load average de 1 minuto exceder duas vezes o número de CPUs lógicas. Trata-se de um limite conservador de qualidade da medição, não diagnóstico de saturação de CPU. Registra PSI de CPU/IO/memória quando disponível no Linux. A coleta periódica de Docker stats passa a ser responsabilidade exclusiva do orquestrador no perfil prolongado, com intervalo de 15 s após cada amostra, evitando coletores duplicados. O limite P95 de 1000 ms e o perfil curto permanecem inalterados.
