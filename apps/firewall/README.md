# Firewall HTTP do Banco Aurora

> **Documentação técnica consolidada (03/11/2026):** [índice atualizado, diagramas Draw.io, operação, serviços, segurança e validação](../../docs/README.md). Este guia histórico/especializado permanece disponível e foi preservado.

## Papel e limites

O contêiner usa Nginx como firewall de camada 7 (HTTP), à frente do gateway. Ele não é um firewall de kernel e não pretende filtrar todo pacote entre todos os contêineres. A proteção de rede é feita também pela segmentação do Docker Compose; somente o firewall publica portas no host.

Fluxo:

    host -> firewall -> gateway -> frontend / auth-service / accounts-api / payments-service
    load-generator -> rede client_net (interna) -> firewall

O firewall participa de edge_net e client_net. Os gateways participam de edge_net e bank_net. Frontend, APIs e banco não têm porta HTTP publicada; o PostgreSQL de apoio do Zabbix fica restrito à rede de monitoramento e sua porta administrativa não é publicada. O load-generator usa apenas client_net, uma rede Docker interna, portanto não alcança o gateway por um caminho alternativo.

## Regras aplicadas

| Regra | Comportamento | Motivo |
|---|---|---|
| Portas de entrada | Host só publica 127.0.0.1:8080 (gateway principal) e 127.0.0.1:8090 (standby manual) | Não expor o ambiente de laboratório automaticamente à LAN/Internet |
| Métodos HTTP | GET, HEAD, POST, PUT, DELETE e OPTIONS; demais métodos retornam 405 | PUT atende atualizações autenticadas de preferências; DELETE atende revogação de sessão e remoção de chave Pix |
| Tamanho do corpo | Máximo 100 KiB; requisição grande é rejeitada antes da API | Igual ao limite das APIs |
| Autenticação | 5 requisições por segundo por IP, burst 10 | Reduz força bruta e picos contra login/cadastro/OAuth |
| Outras APIs | 30 requisições por segundo por IP, burst 60 | Evita que um cliente monopolize a borda sem limitar excessivamente chamadas normais |
| Conexões | Máximo de 40 conexões simultâneas por IP | Limita conexões lentas/abertas em excesso |
| Rotas internas | /metrics, métricas por serviço, /docs, /redoc e /openapi.json retornam 404 | Não expor métricas ou documentação de debugging |
| Arquivos sensíveis | Bloqueia .env, .git, dumps SQL, logs e backups por URL | Reduz risco de publicação acidental |
| Cabeçalhos | X-Content-Type-Options, X-Frame-Options, Referrer-Policy; remove X-Powered-By | Defesa básica para o frontend |
| Logs | URI sem query string, método, status, duração e upstream; sem body, código OAuth ou state | Evita colocar credenciais OAuth presentes na query string nos logs |

O gateway repete o bloqueio de métricas como defesa em profundidade. A regra de rate limiting principal fica neste contêiner para evitar duplicar políticas.

## Operação

- Subir: `docker compose -f infra/docker-compose.yml up -d --build`
- Conferir: `curl -i http://127.0.0.1:8080/firewall-health`
- Verificar configuração: `docker compose -f infra/docker-compose.yml exec firewall nginx -t`
- Testes básicos após subir: `bash scripts/test-firewall.sh`
- A porta 8090 passa pelo mesmo firewall e encaminha ao gateway standby; o failover é manual, não HA automático.
- O perfil Compose `autoscaling` não é ativado por padrão porque o autoscaler precisa do socket Docker, que equivale a controle privilegiado do host.

## Limitações importantes

O firewall escuta HTTP sem TLS porque o Compose é um laboratório local com portas presas a loopback. Para uso remoto, publique somente essa borda atrás de TLS e firewall de rede, configure explicitamente os proxies confiáveis e permita somente os IPs necessários no host. Não publique gateways, APIs, banco, Prometheus, Grafana ou Loki. O rate limit depende do IP que chega ao contêiner; se houver reverse proxy, configure como confiar apenas no endereço desse proxy, nunca num cabeçalho X-Forwarded-For arbitrário.

Este contêiner é um filtro HTTP, não substitui regras nftables/iptables do host nem políticas de rede Kubernetes.
