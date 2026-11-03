# CJ Bank — referências para futura reformulação do frontend

> **Solicitação registrada em 03/11/2026.** Estas **oito URLs foram fornecidas pelo mantenedor** para preservar inspirações de design e UX. Objetivo: retomar a modernização do frontend **depois** de estabilizar a implantação e os testes do CJ-PROJECT. **Status: PLANEJADO — nenhuma implementação de frontend autorizada nesta etapa.**

## Referências originais, mantidas integralmente e na ordem recebida

| Nº | Referência | URL original | Possível estudo visual/UX para CJ Bank |
| --- | --- | --- | --- |
| 1 | Letter | https://letter.craftedbygc.com/ | Linguagem premium para produtos bancários, composição elegante de cartões, ênfase visual em segurança e recursos. |
| 2 | Cleo | https://web.meetcleo.com/ | Onboarding convidativo, comunicação clara, visualização de gastos, personalidade e feedback contextual da interface. |
| 3 | Cipher Digital | https://cipherdigital.com/ | Tipografia marcante, hierarquia editorial, contraste e narrativa institucional de tecnologia/infraestrutura. |
| 4 | Armor | https://www.armor-bd.com/ | Referência indicada pelo usuário; analisar visualmente layouts, hierarquia e identidade na etapa de design (conteúdo textual não foi recuperado com confiabilidade). |
| 5 | KAIB | https://kaib-invest.com/ | Linguagem institucional de finanças/investimentos, estética tecnológica e apresentação de serviços em seções claras. |
| 6 | Cheggout | https://www.cheggout.com/ | Apresentação modular de benefícios/engajamento e estrutura de seções comerciais. |
| 7 | Xapo Bank | https://www.xapobank.com/en | Experiência de marca bancária digital, percepção de confiança, navegação e apresentação de funcionalidades financeiras. |
| 8 | Speedy | https://speedy.io/ | Clareza e simplicidade de fluxos financeiros, saldos, transferências e overview em uma única interface. |

**Importante:** esses domínios são referências **visuais e de experiência**; não são dependências, fornecedores, integrações nem aprovações. Preservar links para a pesquisa posterior não implica copiar design, logotipos, imagens, textos, marcas ou elementos protegidos. Os sites podem mudar após o registro desta lista.

## Contexto do frontend atual (ponto de partida da próxima fase)

- Runtime: `apps/frontend/server.js`, Node.js/Express.
- Telas HTML atuais: `login.html`, `cadastro.html`, `dashboard.html`, `conta.html`, `transferencias.html`, `pagamentos.html`, `pix.html`, `perfil.html`.
- Código e estilos: `apps/frontend/public/assets/js` e `apps/frontend/public/assets/css`; a aplicação usa o gateway em origem única e mantém lógica de autenticação, conta, Pix, pagamentos, MFA e sessões.
- **Ponto importante para futura migração:** `scripts/test-frontend-integration.cjs` e partes da CI verificam que telas e estilos antigos foram preservados em relação à branch `Tiago`. Uma reformulação **intencionalmente altera** esses arquivos; será preciso atualizar os testes de preservação visual para novos snapshots/critérios de aceitação, **sem remover** testes de contratos, autenticação, navegação e integração.

## Proposta de roteiro para quando o usuário autorizar

1. **Auditoria do frontend atual:** inventariar todas as telas/estados (loading, vazio, erro, sucesso), componentes, acessibilidade e endpoints consumidos.
2. **Análise visual das oito referências:** observar grids, contraste, tipografia, densidade de informação, navegação, microinterações, responsividade, uso de ilustrações e comunicação de segurança. Registrar prints apenas se autorizado/necessário e conforme direitos de uso.
3. **Definição de direção visual original:** identidade própria do CJ Bank (paleta, tipos, ícones, motion), sem replicação de marcas externas. Preparar proposta desktop + mobile web.
4. **Design system:** tokens, componentes reutilizáveis (sidebar, header, cards de saldo, tabelas/extrato, formulários, confirmação de transferência, notificações, modais) e variantes acessíveis; decidir melhorias de stack apenas após analisar custo/benefício (KISS).
5. **Entrega por telas e prioridade:** login/cadastro → dashboard → conta/extrato → transferências/Pix → pagamentos → perfil/segurança; manter compatibilidade com APIs existentes.
6. **Qualidade e segurança:** contrastes, navegação por teclado, labels, layout responsivo, validação, escape de dados, estados de erro, privacidade de informações e prevenção de cliques duplicados em transações.
7. **Testes e roll-out:** atualizar snapshots/tests legitimamente, manter testes funcionais, validar E2E usando contas fictícias e documentar regressões e decisões.
8. **Documentação e release:** atualizar guias de frontend, capturas/design tokens aprovados, acessibilidade, instruções e roteiro de rollback.

## Recomendação futura a apresentar quando o assunto for retomado

> **Próxima melhoria proposta:** "Vamos reformular o frontend do CJ Bank, usando Letter, Cleo, Cipher Digital, Armor, KAIB, Cheggout, Xapo Bank e Speedy como referências de linguagem visual/UX — mantendo uma identidade própria, a lógica bancária atual e os contratos das APIs. Podemos começar pela auditoria das telas e pelo design system, antes de mudar o código?"

**Critério de início:** aceite explícito para iniciar o redesign. Até então **não modificar** HTML/CSS/JS, endpoints, pipelines nem telas por causa destas referências.

**Materiais relacionados:** [guia atual do frontend](../apps/frontend/README.md), [guia de instalação/testes](INSTALLATION_AND_TEST_HISTORY.md), [documentação central](README.md).
