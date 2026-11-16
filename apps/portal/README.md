# Portal legado — referência histórica fora da stack principal

> Base `node:24.22.2-alpine3.24`, Express `^4.22.3`, prom-client `^15.1.3` no [package.json](package.json). **Não está definido como serviço na stack `infra/docker-compose.yml` da main.**

O diretório `apps/portal` conserva uma implementação histórica de frontend, seu Dockerfile e código de suporte, para comparação/migração. A aplicação **atual** é [`apps/frontend`](../frontend/README.md), servida como `frontend:3000` atrás do gateway Nginx.

## O que existe

- `Dockerfile`: build Node/Express de portal, com arquivos estáticos próprios.
- `package.json` e `package-lock.json`: versões npm e transitive locks do portal histórico.
- `server.js` e `public/`: aplicação e assets legados (quando presentes no snapshot).
- Não há serviços/portas/volumes do portal incluídos na implantação principal; não afirmar acesso a partir do `https://cjbank.com`.

## Condutas e validação

O código pode ser inspecionado ou testado **em ambiente separado**, mas não deve ser iniciado em paralelo com o frontend atual usando as mesmas portas/volumes sem uma proposta de migração. Não apontar o gateway da `main` para essa aplicação sem atualizar contratos/testes/documentação. Para o deploy suportado siga [instalação da main](../../docs/INSTALL_HTTPS_NEW_PC.md) e [frontend atual](../frontend/README.md).

**Status:** preservado para rastreabilidade, não executado no Compose principal.
