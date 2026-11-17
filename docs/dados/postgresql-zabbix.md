# PostgreSQL do Zabbix

[Índice da área](README.md) · [Documentação](../README.md)

O PostgreSQL 16 dedicado ao Zabbix armazena histórico operacional, não o ledger. Possui volume zabbix_db_data e rede separada. [Compose](../../infra/docker-compose.yml) · [Zabbix](../../monitoring/zabbix/README.md) · [backup separado](../runbooks/BACKUP_RESTAURACAO.md).
