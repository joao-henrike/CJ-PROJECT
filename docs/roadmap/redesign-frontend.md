# CJ Bank — referências WEB e MOBILE para futura reformulação do frontend

> **Registro inicial: 03/11/2026; pesquisa mobile complementar: 03/11/2026.** Este documento reúne, **no mesmo lugar**, os **8 sites web enviados pelo usuário** e **14 aplicativos bancários/financeiros mobile pesquisados em fontes oficiais**. São inspirações de UX e linguagem visual, não dependências nem funcionalidades implementadas. **Status: PLANEJADO — nenhuma alteração do frontend autorizada agora.**

## Visão geral: distinguir a plataforma

| Grupo | Quantidade | O que é | Onde aplicar no CJ Bank |
| --- | ---: | --- | --- |
| **WEB — sites e experiências no navegador** | **8** | Referências originais fornecidas pelo usuário, voltadas sobretudo a apresentação visual, conteúdo, páginas e produto web | `apps/frontend/`: desktop, landing page, navegação e web responsivo |
| **MOBILE — aplicativos bancários/financeiros** | **14** | Produtos iOS/Android para estudar fluxos de conta, cartões, Pix, pagamentos, extratos, notificações e segurança | `apps/mobile/` (Expo/React Native) e adaptação mobile-web das telas `apps/frontend/` |
| **TOTAL** | **22** | Referências externas distintas, preservadas nesta documentação | Pesquisa e protótipos futuros; sem copiar marcas ou telas |

**Atenção:** os links da seção MOBILE levam a **páginas oficiais do produto ou de ajuda**, normalmente acessíveis pelo navegador, mas a **interface de referência é a do aplicativo mobile**, não o site promocional. A descrição de um recurso em fonte oficial não substitui inspeção atualizada do app real; design e disponibilidade variam com versão, país e sistema operacional.

## 1. Referências WEB — originais do usuário, preservadas na ordem recebida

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


## 2. Referências MOBILE — novos aplicativos pesquisados (14)

### Bancos e apps brasileiros (5)

| Nº | App / mercado | Link **oficial** de referência | O que analisar **no aplicativo mobile** | Aplicação potencial no CJ Bank |
| --- | --- | --- | --- | --- |
| M01 | **Nubank** — Brasil | https://nubank.com.br/nu/conta | Home com saldo e ações frequentes; Pix, cartões, organização por seções e visibilidade do saldo | Dashboard, atalhos e experiência Pix de baixa fricção |
| M02 | **Inter Super App** — Brasil | https://inter.co/superapp/ | Navegação entre conta, Pix, cartão, investimentos e extrato; agrupamento de múltiplos recursos | Escalabilidade da navegação sem sobrecarregar a home |
| M03 | **Itaú App** — Brasil | https://www.itau.com.br/app-itau | Cartões, Pix, pagamentos e comprovantes; progressão de tarefas com confirmação | Jornada de transferências, cartões e comprovantes |
| M04 | **C6 Bank** — Brasil | https://www.c6bank.com.br/ | Organização de conta, cartões, crédito, investimentos e produtos em um app | Hierarquia de produtos e acesso rápido a cartões |
| M05 | **Neon** — Brasil (instituição de pagamento) | https://neon.com.br/clientes/conta-digital/pix | Seleção de destinatários, valor e confirmação no fluxo Pix | Fluxo de Pix fictício claro, com revisão de destinatário e valor |

### Bancos e fintechs internacionais (9)

| Nº | App / mercado | Link **oficial** de referência | O que analisar **no aplicativo mobile** | Aplicação potencial no CJ Bank |
| --- | --- | --- | --- | --- |
| M06 | **Revolut** — internacional | https://help.revolut.com/pt-BR/help/accounts/budget-and-analytics/how-can-i-see-my-spending-and-income-analytics/ | Painéis de gastos/receitas, períodos, categorias, comparações e gráficos | Insights financeiros, categorias, gráficos e extratos |
| M07 | **Monzo** — Reino Unido | https://monzo.com/features/pots | Pots, separação de dinheiro, previsão/agenda de contas e organização de gastos | Visualização de saldo disponível, objetivos e pagamentos programados |
| M08 | **N26** — Europa | https://support.n26.com/en-eu/app-and-features/spaces/how-does-spaces-work | Spaces, metas e divisão de dinheiro em unidades visuais | Experiência de contas e saldos organizados, sem confundir com múltiplos ledgers |
| M09 | **Wise** — internacional (plataforma financeira) | https://wise.com/br/money-transfer-app/ | Transferência em etapas, destinatários, detalhes e acompanhamento do status | Transparência em transferências, taxas exibidas e comprovantes (somente se o backend suportar) |
| M10 | **bunq** — Europa | https://www.bunq.com/personal | Money Pockets, cartões virtuais, limites e controles | Cartões demonstrativos e preferências por área/conta |
| M11 | **Starling Bank** — Reino Unido | https://www.starlingbank.com/features/ | Spending Insights, Spaces, extratos, cartões virtuais e divisão de despesas | Extrato pesquisável, filtros e agrupamento de transações |
| M12 | **Mercury** — Estados Unidos (banking para empresas) | https://mercury.com/business-banking | Interface mobile para controle de pagamentos, cartões virtuais, automações e movimentações | Linguagem de interface profissional, confirmação de ações e histórico |
| M13 | **Chime** — Estados Unidos (fintech; serviços bancários por parceiros) | https://help.chime.com/how-do-i-set-up-and-manage-my-notifications-d4b03476 | Alertas de saldo, transações, preferências e mensagens | Feedback de eventos de conta e notificações relevantes |
| M14 | **Cash App** — Estados Unidos (plataforma financeira, não banco) | https://cash.app/bank | Ações rápidas de enviar/receber, cartão, metas e economia | Fluxos curtos de pagamento e organização visual de ações |

**Fontes oficiais confirmadas na pesquisa (03/11/2026):** descrições dos produtos e de seus recursos nas páginas dos próprios provedores listadas nas tabelas. Exemplos de materiais particularmente úteis para analisar decisões de UX: [Nubank — como o app foi reorganizado em abas](https://building.nu.com/how-we-created-tabs/), [Monzo — Pots](https://monzo.com/features/pots), [Revolut — analytics de gastos](https://help.revolut.com/pt-BR/help/accounts/budget-and-analytics/how-can-i-see-my-spending-and-income-analytics/), [Starling — spending insights](https://www.starlingbank.com/features/spending-insights/) e [Inter — funções do Super App](https://inter.co/banking/).

**Limitação da pesquisa:** foram conferidas descrições públicas oficiais, não percorridos fluxos autenticados dos aplicativos nem feita uma auditoria visual dispositivo a dispositivo. As sugestões são **hipóteses de estudo de UX**, e não declarações de que determinada tela ou composição permanece igual em todas as versões. Acesso ou criação de conta não é necessário para registrar as referências.

## 3. O que comparar entre WEB e MOBILE

| Dimensão de UX | WEB — prioridade | MOBILE — prioridade |
| --- | --- | --- |
| Hierarquia visual | Landing, tipografia, storytelling e confiança | Saldo, próximas ações e informações essenciais no primeiro viewport |
| Navegação | Header/sidebar, agrupamento, rotas e breadcrumbs | Barra inferior, tabs, retorno previsível, navegação por tarefa |
| Operações | Formulários, tabelas detalhadas, multi-coluna | Fluxos curtos: destinatário → valor → revisão → confirmação → comprovante |
| Dados financeiros | Extratos com filtros, comprovantes, gráficos | Resumo de gastos, cartões compactos, histórico explorável |
| Segurança percebida | Mensagens claras, estados, sessões, privacidade | Ocultar saldo, feedback de autenticação, revisão antes de transacionar |
| Acessibilidade | Teclado, contraste, foco, semântica e responsividade | Área de toque, leitura assistiva, contraste, fonte dinâmica |
| Estados | Loading, erro, vazio, sucesso e timeout visíveis | Loading, erro de rede, prevenção de duplo toque e retry idempotente |

### Curadoria inicial para a próxima fase

**WEB, para direção visual:** começar com **Letter, Cipher Digital, Xapo Bank e Cleo**. As demais quatro referências continuam registradas e devem ser examinadas antes de decidir o design system.

**MOBILE, para fluxo bancário:** começar por **Nubank, Monzo, Revolut, N26, Inter e Wise**. Para cartões, complementar com **bunq / Itaú**; para organização financeira, **Starling**; para comunicação de eventos, **Chime**. Estes são pontos de partida para comparação, não rankings objetivos da qualidade dos apps.

**Principais entregáveis futuros:** moodboard dividido em WEB/MOBILE; matriz de telas e estados; fluxogramas dos percursos de login, conta, transferência, Pix fictício, pagamentos e cartão; tokens do design system; protótipos desktop e mobile; testes acessíveis e E2E.

## Contexto do frontend atual (ponto de partida da próxima fase)

- Runtime: `apps/frontend/server.js`, Node.js/Express.
- Telas HTML atuais: `login.html`, `cadastro.html`, `dashboard.html`, `conta.html`, `transferencias.html`, `pagamentos.html`, `pix.html`, `perfil.html`.
- Código e estilos: `apps/frontend/public/assets/js` e `apps/frontend/public/assets/css`; a aplicação usa o gateway em origem única e mantém lógica de autenticação, conta, Pix, pagamentos, MFA e sessões.
- **Ponto importante para futura migração:** `scripts/test-frontend-integration.cjs` e partes da CI verificam que telas e estilos antigos foram preservados em relação à branch `Tiago`. Uma reformulação **intencionalmente altera** esses arquivos; será preciso atualizar os testes de preservação visual para novos snapshots/critérios de aceitação, **sem remover** testes de contratos, autenticação, navegação e integração.

## Proposta de roteiro para quando o usuário autorizar

1. **Auditoria do frontend atual:** inventariar todas as telas/estados (loading, vazio, erro, sucesso), componentes, acessibilidade e endpoints consumidos.
2. **Análise das 22 referências (8 WEB e 14 MOBILE):** observar grids, contraste, tipografia, densidade de informação, navegação, microinterações, responsividade, uso de ilustrações e comunicação de segurança. Registrar prints apenas se autorizado/necessário e conforme direitos de uso.
3. **Definição de direção visual original:** identidade própria do CJ Bank (paleta, tipos, ícones, motion), sem replicação de marcas externas. Preparar proposta desktop web + mobile web + app nativo React Native/Expo, observando que as duas interfaces possuem necessidades diferentes.
4. **Design system:** tokens, componentes reutilizáveis (sidebar, header, cards de saldo, tabelas/extrato, formulários, confirmação de transferência, notificações, modais) e variantes acessíveis; decidir melhorias de stack apenas após analisar custo/benefício (KISS).
5. **Entrega por telas e prioridade:** login/cadastro → dashboard → conta/extrato → transferências/Pix → pagamentos → perfil/segurança; manter compatibilidade com APIs existentes.
6. **Qualidade e segurança:** contrastes, navegação por teclado, labels, layout responsivo, validação, escape de dados, estados de erro, privacidade de informações e prevenção de cliques duplicados em transações.
7. **Testes e roll-out:** atualizar snapshots/tests legitimamente, manter testes funcionais, validar E2E usando contas fictícias e documentar regressões e decisões.
8. **Documentação e release:** atualizar guias de frontend, capturas/design tokens aprovados, acessibilidade, instruções e roteiro de rollback.

## Recomendação futura a apresentar quando o assunto for retomado

> **Próxima melhoria proposta:** "Vamos modernizar as interfaces WEB e MOBILE do CJ Bank, usando as 8 referências web originais e os 14 apps pesquisados (como Nubank, Revolut, Monzo, N26, Inter e Wise), sem copiar marcas, mantendo os contratos atuais e distinguindo claramente os fluxos de navegador e app Expo. Podemos começar pelo inventário de telas e por um design system compartilhado?"

**Critério de início:** aceite explícito para iniciar o redesign. Até então **não modificar** HTML/CSS/JS, endpoints, pipelines nem telas por causa destas referências.

**Materiais relacionados:** [guia atual do frontend](../../apps/frontend/README.md), [app mobile](../../apps/mobile/README.md), [guia de instalação/testes](../historico/validacoes/instalacao-e-testes.md), [documentação central](../README.md).
