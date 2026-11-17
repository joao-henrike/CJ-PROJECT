# Microsserviços

[Índice da área](README.md) · [Documentação](../README.md)

Frontend Express serve páginas públicas; Nginx roteia as requisições às APIs FastAPI. Auth controla identidade, Accounts possui o ledger e Payments delega transações. MariaDB é primário único; PostgreSQL serve apenas Zabbix. Consulte [backend](../aplicacao/backend.md), [contratos](../referencia/catalogo-de-apis.md) e [Compose](../../infra/docker-compose.yml).
