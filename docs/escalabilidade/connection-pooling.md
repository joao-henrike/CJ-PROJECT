# Pooling MariaDB

[Índice da área](README.md) · [Documentação](../README.md)

Pools padrão de 8 conexões por réplica de Auth/Accounts, espera de aquisição de 2 s. Com duas réplicas de cada, até 32 conexões de aplicação. O limite agrega serviços e reservas operacionais; o prazo de aquisição não é limite de uma transação já aberta. [Código](../../apps/backend/common/aurora_common/db.py) · [guia](concorrencia.md).
