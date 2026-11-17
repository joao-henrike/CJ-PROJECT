# Fluxo de requisições

[Índice da área](README.md) · [Documentação](../README.md)

Cliente → TLS Edge (HTTPS) → Firewall HTTP → Gateway Nginx → Frontend/Auth/Accounts/Payments. Auth e Accounts usam MariaDB; Payments chama Accounts. A entrada HTTPS não implica mTLS interno. Em caso de falha, diagnostique por camada com [runbook de rede](../runbooks/REDE_HTTPS.md). Consulte [diagramas](../diagrams/README.md).
