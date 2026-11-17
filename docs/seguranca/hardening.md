# Hardening

[Índice da área](README.md) · [Documentação](../README.md)

O overlay define recursos, logging, no-new-privileges e sistemas de arquivos somente leitura onde aplicável. Os backends executam sem root e os arquivos de código são de propriedade root com leitura permitida ao usuário de runtime. [Overlay](../../infra/docker-compose.security.yml) · [fronteiras](modelo-de-ameacas.md).
