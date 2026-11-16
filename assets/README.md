# Assets — recursos de apresentação e identidade visual

O diretório contém [`cj-bank-banner.jpg`](cj-bank-banner.jpg), imagem usada no topo do [README da raiz](../README.md). Ela é **recurso da documentação/repositório**, não contém lógica de frontend, servidor, banco ou observabilidade.

A imagem de logotipo usada pelas telas de frontend fica em [`apps/frontend/public/assets/images/logo.png`](../apps/frontend/public/assets/images/logo.png), que pertence à aplicação web e é servida pelo Express. Não confunda as duas fontes.

Ao substituir recursos gráficos, verifique licença/autorização, peso/tamanho da imagem, responsividade, descrição alternativa e compatibilidade com a CI de frontend (alguns testes históricos comparam hashes). Consulte [frontend](../apps/frontend/README.md), [arquitetura](../docs/ARCHITECTURE_CURRENT.md) e [runbook de deploy seletivo](../docs/runbooks/DEPLOY_ATUALIZACAO.md).
