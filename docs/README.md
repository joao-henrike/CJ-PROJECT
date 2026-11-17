# Central de documentação — CJ BANK

[Página inicial do projeto e central principal](../README.md#central-de-documentação) · [Instalação completa](instalacao/instalacao-completa.md) · [Inventário versionado](referencia/inventario-de-arquivos.md)

A documentação é organizada por responsabilidade. O código, manifests, schema SQL e configurações versionadas prevalecem sobre textos datados. O CJ Bank é um laboratório acadêmico fictício, não um banco real. Diferencie declarado no repositório, implementado, testado em CI e observado em runtime.

| Área | Conteúdo |
| --- | --- |
| [Instalação](instalacao/README.md) | requisitos; instalacao completa; configuracao env; novo computador; https local |
| [Arquitetura](arquitetura/README.md) | arquitetura geral; microsservicos; redes e portas; fluxo de requisicoes; dependencias |
| [Aplicação](aplicacao/README.md) | backend; contratos de servicos; frontend web; mobile; auth service |
| [Dados](dados/README.md) | mariadb; postgresql zabbix; modelo entidade relacionamento; dicionario de dados; integridade transacional |
| [Segurança](seguranca/README.md) | modelo de ameacas; hardening; firewall; autenticacao e autorizacao; mfa |
| [Escalabilidade](escalabilidade/README.md) | concorrencia; evolucao; paralelismo; load balancing; autoscaling |
| [Observabilidade](observabilidade/README.md) | arquitetura; manual; catalogo de telemetria; prometheus; grafana |
| [Operação](operacao/README.md) | manual operacional; inicializacao; atualizacao; manutencao; troubleshooting |
| [Qualidade](qualidade/README.md) | ci cd; testes unitarios; testes integracao; testes e2e; testes seguranca |
| [Referência técnica](referencia/README.md) | catalogo de apis; catalogo de modulos; inventario de arquivos; catalogo de configuracoes; versoes e dependencias |
| [Histórico](historico/README.md) | decisoes arquiteturais; changelog; decisoes / 2026 11 16 criptografia; decisoes / 2026 10 29 arquitetura; migracoes / backend python |
| [Roadmap](roadmap/README.md) | melhorias planejadas; alta disponibilidade; evolucao pos quantica; redesign frontend |
| [Runbooks](runbooks/README.md) | Procedimentos controlados de operação |
| [Playbooks](playbooks/README.md) | Diagnóstico e resposta a incidentes |
| [Diagramas](diagrams/README.md) | Diagramas editáveis e visuais |
| [Evidências](../evidence/README.md) | Resultados de execução e critérios de registro |
| [GitHub Actions e Dependabot](../.github/CI.md) | CI, qualidade e dependências |

## Wiki do projeto

[Wiki nativa](https://github.com/joao-henrike/CJ-PROJECT/wiki) · [Guia de geração e publicação](wiki/README.md).

## Regras de manutenção

- Manuais de componentes próximos ao código complementam a documentação central; não duplicar tutoriais extensos.
- Documentos anteriores foram reorganizados, com páginas de encaminhamento e registro original preservado. Consulte [histórico](historico/README.md).
- Não versionar segredos, bancos, tokens, certificados privados ou evidências contendo dados pessoais.
- Atualizar a árvore de arquivos com o gerador antes de publicar novas mudanças; a CI verifica inventário e links.
