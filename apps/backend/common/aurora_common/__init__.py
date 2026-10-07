"""Biblioteca interna compartilhada pelos serviços do backend (sem regra de negócio).

Concentra o que antes estava duplicado nos três `app.js`: log JSON, métricas
Prometheus, tratamento de erros, JWT, acesso ao banco e configuração.
"""
