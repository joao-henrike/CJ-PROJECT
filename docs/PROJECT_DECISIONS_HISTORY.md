# CJ-PROJECT — decisões e registro de continuidade

> Registro incremental de decisões do usuário e de evidências técnicas, distinto de um changelog automático de commits. Não afirmar que testes foram executados quando apenas foram descritos.

## 03/11/2026 — Provisão automática de dashboards Grafana

- Fonte dos dois novos dashboards: branch `Alisson`, diretório `Monitoramento` (`Disponibilidade-dos-Servicos` e `Transacoes-Bancarias`).
- Integração na `main`: adicionar JSONs ao diretório de provisioning, manter `overview.json`, adaptar nomes dos datasources ao Compose e assegurar autoimportação.
- Estado confirmado via [Actions run 41727803049](https://github.com/joao-henrike/CJ-PROJECT/actions/runs/41727803049): job independente `Validate Grafana dashboard auto-import` **PASS**; Grafana API identificou **3 dashboards / 27 painéis**.
- Estado não resolvido: a suíte de backend do mesmo período falhou em `accounts-api/tests/integration/test_hardening.py`, pois teste legado espera HTTP 200 para `Authorization: Token` e implementação retorna 401. **Não confundir** com falha de provisionamento Grafana.
- Risco conhecido: métricas Prometheus por service hostname podem não cobrir todas as réplicas; dashboards importados não garantem séries de dados antes do tráfego.

## 03/11/2026 — Procedimento operacional e próximos passos

- Pedido: **preservar na documentação o procedimento completo de baixar, executar e testar o projeto**, para histórico e reexecução.
- Entrega documental: [INSTALLATION_AND_TEST_HISTORY.md](INSTALLATION_AND_TEST_HISTORY.md) com clone/configuração/start, healthchecks, Grafana, firewall/rede, backend isolado, E2E, smoke test, validação extrema, logs e segurança de volumes.
- Pedido subsequente: **registrar oito referências visuais do usuário** para posterior melhoria do frontend, sem alterar o frontend agora. URLs e plano em [FRONTEND_REDESIGN_REFERENCES.md](FRONTEND_REDESIGN_REFERENCES.md).
- Próxima proposta (somente quando retomada/autorizada): **auditar o frontend atual e elaborar design system original inspirado nas referências; depois implementar tela a tela**. Exige atualização controlada dos testes históricos que exigem HTML/CSS originais da branch `Tiago`.
- Limite da mudança atual: **somente documentação**. Não altera CI, backend, Docker, segurança, dashboards nem arquivos da interface.

## 03/11/2026 — Pesquisa de apps bancários para UX MOBILE

- Pedido: ampliar o mesmo documento de referências existente, preservando os oito links WEB do usuário e **rotulando explicitamente** WEB versus MOBILE.
- Pesquisa em páginas oficiais: **14 apps móveis bancários/financeiros** — Nubank, Inter, Itaú, C6 Bank, Neon, Revolut, Monzo, N26, Wise, bunq, Starling Bank, Mercury, Chime e Cash App.
- Entrega: arquivo consolidado [FRONTEND_REDESIGN_REFERENCES.md](FRONTEND_REDESIGN_REFERENCES.md), agora com **22 referências (8 WEB + 14 MOBILE)**, URLs originais preservadas, links de fontes oficiais para apps, matriz de dimensões UX e pontos de estudo para telas web e mobile.
- Pesquisa pública não substitui walkthrough das versões atuais dos aplicativos; descrições são diretrizes de estudo, não componentes implementados.
- **Escopo desta alteração:** somente documentação e histórico, sem HTML/CSS/JS, interfaces mobile, configurações Docker ou CI modificados.
- Sugestão futura: iniciar pela auditoria das telas existentes, comparando WEB (identidade/estrutura) e MOBILE (fluxos de conta/Pix/extratos) antes de implementar.

## Como manter o registro

Após uma mudança relevante, adicione uma seção datada com: motivação, escopo, caminhos alterados, testes realmente executados e links de evidência, pendências e próximos passos. Nunca armazene credenciais, URLs com tokens, dados reais de clientes ou dumps de bancos aqui.
