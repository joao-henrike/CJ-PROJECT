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
