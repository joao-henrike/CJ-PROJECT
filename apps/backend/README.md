# Backend — CJ Bank

Três APIs FastAPI assíncronas e a biblioteca Python compartilhada. Um worker por contêiner; escala horizontal via réplicas. MariaDB é o ledger de referência.

| Componente | Responsabilidade |
| --- | --- |
| [auth-service](auth-service/README.md) | Identidade, cadastro, login e sessões |
| [accounts-api](accounts-api/README.md) | Contas, ledger, Pix simulado, cartões, agendamentos e PQC experimental |
| [payments-service](payments-service/README.md) | Pagamentos delegados à API de contas |
| [common](common/README.md) | Banco, ASGI, métricas, segurança e helpers |

[Manual completo](../../docs/aplicacao/backend.md) · [Contratos HTTP](../../docs/referencia/catalogo-de-apis.md) · [Instalação](../../docs/instalacao/instalacao-completa.md) · [Concorrência](../../docs/escalabilidade/concorrencia.md) · [Testes](../../docs/qualidade/README.md)
