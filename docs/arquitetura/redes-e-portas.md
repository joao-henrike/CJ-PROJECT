# Redes e portas

[Índice da área](README.md) · [Documentação](../README.md)

As redes declaradas são client_net, edge_net, bank_net, data_net, observability_net e zabbix_net. No HTTPS local, a borda publica 443 em loopback; o overlay remove a publicação do firewall. MariaDB expõe 3307 somente em loopback. A documentação de rede completa e matriz de portas estão em [configurações](../referencia/catalogo-de-configuracoes.md), [infra](../../infra/README.md) e [TLS](../instalacao/https-local.md). Configuração real depende do .env e overlays ativos.
