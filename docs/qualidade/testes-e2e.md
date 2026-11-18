# Testes E2E

[Índice da área](README.md) · [Documentação](../README.md)

Valide cadeia HTTPS, frontend, APIs, MariaDB, métricas e logs. Testes mutantes só na stack isolada. [Runbook ponta a ponta](../runbooks/VALIDACAO_PONTA_A_PONTA.md) · [matriz](matriz-de-validacao.md).

## Pix e PQC na instalação HTTPS local

Com a instalação acadêmica local já ativa em modo PQC (scripts/up-pqc.sh), execute:

~~~bash
python3 scripts/test-pix-pqc-live.py --apply
~~~

Cria duas contas sintéticas novas no MariaDB da instalação via fixture administrativa local usando o papel já autorizado da aplicação; não é cadastro público e não testa OTP de cadastro. Senhas aleatórias são mantidas apenas em memória, sem exibir credenciais, tokens, segredos ou seed. Faz login real e dois Pix por chaves aleatórias pela borda HTTPS, validando CA, hostname e oferta exclusiva X25519MLKEM768 em **cada requisição**, sem resolução de DNS público. Obtém chave pública esperada do signer configurado em container local, compara com o endpoint e verifica quatro comprovantes ML-DSA-65 e quatro alterações inválidas. Revoga as sessões criadas ao final; não remove contas/ledger fictícios nem modifica saldos preexistentes. Cada repetição cria duas contas fictícias adicionais. Somente executar em laboratório autorizado, sem acesso público e sem dados/dinheiro reais. Não implica E2EE, TLS híbrido interno, PQC em repouso, login via navegador ou assinatura no commit. Em falha, os registros de teste permanecem para diagnóstico; não repetir cegamente. O comando não sobe/recria serviços.
