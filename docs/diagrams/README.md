# CJ Bank — diagramas oficiais do repositório

Arquivo principal: **[CJ-Bank-Arquitetura-Atual.drawio](CJ-Bank-Arquitetura-Atual.drawio)**. Abra no [diagrams.net](https://app.diagrams.net/) via **File → Open From → Device**, ou no editor Draw.io do VS Code. É XML nativo, com **cinco páginas editáveis**:

1. **Visão geral** — host Docker, componentes, ligações e planos.
2. **Redes e isolamento** — as seis bridges, participantes e acesso entre zonas.
3. **Fluxos bancários e dados** — autenticação, transferências, Pix, pagamentos, cartões e tabelas.
4. **Observabilidade** — Prometheus, Alertmanager, Grafana, Loki, Alloy e Zabbix.
5. **Operação, escala e evolução** — Compose, CI, perfis opcionais e Kubernetes separado.

O estilo (fundo escuro, áreas delimitadas, cores por função, conectores rotulados) segue a **referência estética** do diagrama CloudStart fornecido, sem reutilizar **nenhum componente de AWS**. Ícones/retângulos são formas editáveis, não uma imagem achatada. Cores e dimensões são visuais, não uma atribuição de privilégio ou prova de disponibilidade.

**Regra de fidelidade:** elementos declarados no Compose são runtime configurado; componentes opcionais têm linhas pontilhadas; Kubernetes é apenas referência de migração; relações de observabilidade que não estão comprovadas por scrape individual não devem ser interpretadas como cobertura completa. Referência documental: [centro técnico](../README.md).
