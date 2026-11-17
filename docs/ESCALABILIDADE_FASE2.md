# Escalabilidade fase 2

## Implementação

- Fila durável de agendamentos em MariaDB: um job por transação com FOR UPDATE SKIP LOCKED, preservando ledger, reserva, recibo e estado até COMMIT. Um worker por réplica; lote padrão 20 e ciclo de 5s. Erro de ciclo é registrado; transações não confirmadas voltam a ser elegíveis. Não é uma fila genérica e não muda o contrato síncrono de Pix, transferência ou pagamento.
- Cache HTTP de arquivos públicos sob assets/ por 300s com revalidação (ETag/Last-Modified). HTML revalida sempre. Não cachear dados de conta/autorização. Redis não é ativado nesta fase: ainda não há leitura compartilhada segura que justifique uma nova dependência; cache HTTP evita tráfego e custo sem acrescentar um serviço.
- Três índices candidatos para extratos filtrados por kind e listagem de agendamentos. Instalações novas recebem os índices; base existente exige backup e janela de manutenção. Não afirmar ganho sem EXPLAIN e medição; índices também aumentam custo de escrita e armazenamento.
- Dashboard Grafana Banco Aurora — Capacidade e Concorrência, UID cjbank-capacity, dez painéis reais de Prometheus. Coleta e dados precisam ser confirmados na instância.
- MariaDB continua single-primary: não alterar volumes ou habilitar múltiplos escritores automaticamente. A configuração HA depende de hosts distintos, replicação observada, fencing, backups restauráveis, RPO/RTO, failover testado e proteção contra split-brain. Uma segunda cópia de contêiner com volume compartilhado não fornece HA. Leituras de saldo e autorização permanecem no primário.

## Operação

Atualize e use o inicializador habitual. Depois, recarregue Prometheus conforme o guia de concorrência. Para aplicar os índices a uma base já existente, somente após backup validado e em janela de manutenção:

~~~bash
bash scripts/migrate-performance-indexes.sh --apply
~~~

Use EXPLAIN nas consultas equivalentes com dados sintéticos e acompanhe P95, conexões, locks e custo de escrita antes/depois. Testes de concorrência devem usar a base descartável da CI; não execute carga em banco persistente. Não há promessa de RPS ou disponibilidade medida nesta fase.
