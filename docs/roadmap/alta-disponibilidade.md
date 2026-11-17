# Alta disponibilidade

[Índice da área](README.md) · [Documentação](../README.md)

O MariaDB atual é primário único. Proposta: hosts distintos, replicação, backups restauráveis, RPO/RTO definidos, controle de failover e fencing para evitar split-brain. Não compartilhar volume entre dois escritores. A implantação HA ainda não foi realizada. [Dados](../dados/mariadb.md).
