# Agendamentos

[Índice da área](README.md) · [Documentação](../README.md)

As ordens são persistidas em scheduled_transfers. A reserva de saldo e o processamento são transacionais; workers concorrentes reivindicam uma tarefa por transação com SKIP LOCKED. [Código](../../apps/backend/accounts-api/accounts_api/banking_extras.py) · [Fila](../escalabilidade/filas-e-workers.md).
