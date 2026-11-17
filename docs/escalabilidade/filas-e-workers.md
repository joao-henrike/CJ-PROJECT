# Filas e workers

[Índice da área](README.md) · [Documentação](../README.md)

Agendamentos persistentes em MariaDB, uma tarefa por transação, SKIP LOCKED, batch e intervalo configuráveis. Uma falha antes do commit não deve confirmar estado parcial. Não é fila genérica; pagamentos síncronos não foram migrados para broker. [Código](../../apps/backend/accounts-api/accounts_api/banking_extras.py) · [evolução](evolucao.md).
