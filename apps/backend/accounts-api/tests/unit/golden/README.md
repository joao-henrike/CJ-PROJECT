# Vetores de referência

`accounts_golden.json` foi gerado **executando o código JavaScript original** (`maskName`,
`displayHolder`, `kindFor` e as expressões de `limit`/`offset`/`:id` do `app.js` do Node 22,
antes da migração) sobre um corpus de entradas. Os testes Python exigem as mesmas saídas.

Para regenerar (precisa dos fontes pré-migração, p. ex. via `git show <commit>:<arquivo>`):

    node scripts/golden/generate_golden_vectors.js <accounts app.js> <auth app.js> <saida>
