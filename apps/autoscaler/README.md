> **Atualização:** para a stack HTTPS/PQC, prefira o [controlador no host](../../docs/ESCALABILIDADE_FASE2.md#autoscaler-no-host-httpspqc), com simulação padrão e sem socket montado. O componente abaixo é legado; não execute ambos ao mesmo tempo.

# Auto-scaler — como funciona e limitações conhecidas

> **Documentação técnica consolidada (03/11/2026):** [índice atualizado, diagramas Draw.io, operação, serviços, segurança e validação](../../docs/README.md). Este guia histórico/especializado permanece disponível e foi preservado.

## Mecanismo

Este serviço roda **dentro** de um contêiner, mas comanda o Docker do
**host** através do socket montado (`/var/run/docker.sock`) — o padrão
chamado *Docker-outside-of-Docker*. A cada ciclo (`POLL_INTERVAL_MS`):

1. Consulta o Prometheus: `sum(rate(bank_http_requests_total{servico="X"}[1m]))`
2. Consulta o número real de réplicas no ar (`docker compose ps`, não um
   contador em memória — reflete intervenção manual também)
3. Calcula requisições/segundo **por réplica**
4. Se ultrapassar `SCALE_UP_RPS_PER_REPLICA` e houver espaço até o `max`
   configurado, escala +1. Se cair abaixo de `SCALE_DOWN_RPS_PER_REPLICA` e
   estiver acima do `min`, escala -1.
5. Executa `docker compose up -d --scale <serviço>=<N> --no-recreate
   <serviço>` de verdade.

## Limitação conhecida (leia antes de rodar)

O autoscaler **nunca builda nem rebuilda** imagens — só escala serviços cuja
imagem já existe (criada no `docker compose up -d --build` inicial que você
roda manualmente). Isso é proposital: quando um contêiner com o socket do
Docker montado pede pro daemon do *host* construir uma imagem, os caminhos
de build context (`../apps/backend`) são resolvidos pelo
daemon a partir do **filesystem do host**, não do filesystem interno deste
contêiner — então um `--build` disparado daqui poderia falhar ou usar o
caminho errado, dependendo da configuração exata do host. Ao restringir a
apenas escalar (nunca buildar), esse problema nunca aparece.

**Na prática**: sempre rode `docker compose up -d --build` manualmente pelo
menos uma vez antes de deixar o autoscaler cuidar do resto.

## Se o Docker-outside-of-Docker não funcionar no seu host

Alguns hosts restringem acesso ao socket do Docker por politica de
segurança. Alternativa: rode este mesmo `index.js` **fora** de container,
direto no host (`node apps/autoscaler/index.js`, com
`COMPOSE_PROJECT_DIR` apontando para o caminho real do `infra/` no host) —
a lógica é idêntica, só muda onde o processo roda.

**Monitoramento atual:** use o controlador Python no host com `--metrics`, descrito em [Autoscaling](../../docs/escalabilidade/autoscaling.md). Não habilite o container legado: o novo monitoramento não depende de socket montado nem da sua execução.
