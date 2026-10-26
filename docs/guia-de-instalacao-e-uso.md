# Guia de instalação e uso — Banco Aurora

Este guia explica como obter o projeto, configurar o ambiente, iniciar a aplicação, explorar as funcionalidades, executar as verificações e diagnosticar problemas comuns.

> **Limite de uso:** o Banco Aurora é um laboratório acadêmico. Clientes, saldos, chaves e pagamentos são dados fictícios; o Pix é apenas uma simulação local. Não há integração com SPI/DICT do Banco Central nem movimentação de dinheiro real. Não use o projeto para produção.

## 1. O que o projeto contém

| Componente | Responsabilidade |
|---|---|
| `apps/frontend` | Portal web Node.js/Express: páginas públicas e área autenticada. |
| `apps/backend/auth-service` | Cadastro, login local, OAuth opcional com Google e emissão de JWT. |
| `apps/backend/accounts-api` | Perfil, saldo, extrato, destinatários, transferências e chaves Pix. É o único serviço que grava no ledger e administra as chaves. |
| `apps/backend/payments-service` | Valida pagamentos e encaminha a operação à Accounts API, sem criar um ledger paralelo. |
| `apps/firewall` | Nginx de borda, responsável por controles HTTP, limites e encaminhamento ao gateway. |
| `apps/gateway` | Nginx interno que encaminha as rotas aos serviços de aplicação e distribui tráfego entre réplicas. |
| `infra/docker-compose.yml` | Orquestração principal: serviços, redes, volumes, portas e healthchecks. |
| `db/init` | Schema inicial, dados sintéticos e scripts SQL de evolução. |
| `monitoring/` | Prometheus, regras de alerta e provisionamento do Grafana. |
| `logging/` | Loki e Alloy para armazenamento e coleta de logs dos containers. |
| `apps/load-generator` | Gera requisições sintéticas para alimentar métricas e dashboards. |
| `monitoring/zabbix` | Zabbix Server/Web/Agent 2: disponibilidade de serviços e sinais de erro agregados consultados no Loki. |
| `postgres-exporter` | Exporta métricas SQL do PostgreSQL para Prometheus com a role restrita `pg_monitor`. |
| `apps/autoscaler` | Escalonamento opcional de réplicas por métricas; requer acesso privilegiado ao Docker. |
| `k8s/` | Manifests de referência para uma futura migração a Kubernetes; não são um deploy pronto para produção. |

Os runtimes e imagens têm versões declaradas nos Dockerfiles e em `infra/docker-compose.yml`; as dependências Python estão fixadas nos arquivos `requirements.txt` de cada serviço. O frontend usa faixas de versão declaradas em `package.json` e ainda não possui `package-lock.json`, portanto a resolução das dependências Node não é tão reprodutível quanto a do backend Python. A declaração de uma versão no repositório não equivale, por si só, a uma verificação de suporte ou disponibilidade da imagem.

A arquitetura, as cinco redes, as sub-redes e os principais fluxos estão detalhados em [architecture.md](architecture.md). A documentação especializada inclui [backend](../apps/backend/README.md), [firewall HTTP](../apps/firewall/README.md), [autoscaler](../apps/autoscaler/README.md), [API Pix](pix-api.md), [migração Kubernetes](kubernetes-migration.md) e [segurança](../security/README.md).

## 2. Pré-requisitos

- Acesso ao repositório no GitHub. **O repositório está privado na data desta documentação**, portanto uma pessoa sem permissão não conseguirá cloná-lo.
- Git.
- Docker Engine instalado e em execução.
- Plugin Docker Compose v2; confirme com `docker compose version`.
- OpenSSL, para gerar segredos aleatórios.
- As portas locais `8080`, `8090`, `3001`, `9090`, `9093`, `8081`, `9100`, `3100` e `5433` disponíveis.

O primeiro build baixa imagens-base e instala dependências; por isso o PC precisa de conexão à Internet durante a preparação. Essa conexão serve para obter imagens/pacotes, não para hospedar os serviços da aplicação. Depois de iniciados, os componentes da stack executam em containers locais. Os serviços têm limites explícitos de CPU/memória e os logs Docker rotacionam em até 10 MB × 3 arquivos por container; acompanhe o consumo com `docker stats`.

## 3. Baixar e configurar

Clone o repositório e entre na pasta:

```bash
git clone https://github.com/joao-henrike/CJ-PROJECT.git
cd CJ-PROJECT
cp infra/.env.example infra/.env
```

Abra `infra/.env` em um editor e defina valores fortes e **diferentes** para `POSTGRES_PASSWORD`, `DB_APP_PASSWORD`, `DB_EXPORTER_PASSWORD`, `JWT_SECRET`, `GRAFANA_ADMIN_PASSWORD`, `ZABBIX_DB_PASSWORD`, `ZABBIX_DB_ROOT_PASSWORD` e `ZABBIX_ADMIN_PASSWORD`. Gere valores aleatórios com:

```bash
for name in POSTGRES_PASSWORD DB_APP_PASSWORD DB_EXPORTER_PASSWORD JWT_SECRET GRAFANA_ADMIN_PASSWORD ZABBIX_DB_PASSWORD ZABBIX_DB_ROOT_PASSWORD ZABBIX_ADMIN_PASSWORD; do
  printf '%s=' "$name"
  openssl rand -hex 32
done
```

Copie cada valor para a variável correspondente. Não reutilize senhas entre serviços. Use pelo menos 24 caracteres para `ZABBIX_ADMIN_PASSWORD`; o bootstrap troca a senha inicial de fábrica pela senha configurada. Não compartilhe nem versione `infra/.env`: o arquivo é ignorado pelo Git. O `.env.example` é apenas um modelo e não deve conter segredos reais.

Para uma demonstração 100% local, deixe `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` e `GOOGLE_CALLBACK_URL` vazias e use o cadastro/login local. Google OAuth é uma integração externa opcional e não é necessária para executar a stack.

## 4. Iniciar a aplicação

Execute os comandos a partir da pasta `infra`:

```bash
cd infra
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

- `docker compose config --quiet` valida a configuração renderizada antes da inicialização.
- `docker compose up -d --build` constrói as imagens locais e inicia a stack em segundo plano.
- `docker compose ps` mostra o estado dos serviços.

Na primeira execução, a construção das imagens e a inicialização do banco podem demorar mais. Aguarde os healthchecks existentes dos serviços de aplicação ficarem saudáveis e confira os demais serviços em `docker compose ps` antes de executar os testes. Nem todos os serviços de monitoramento definem um healthcheck do Compose. Se um serviço falhar, consulte os logs em [Diagnóstico](#10-diagnóstico).

### Réplicas, balanceamento e auto-scaling

Por padrão, o Compose inicia duas réplicas do frontend, das três APIs e do
gateway principal. O firewall distribui tráfego entre gateways; cada gateway
distribui requisições entre réplicas por DNS dinâmico. Prometheus monitora cada
IP de réplica separadamente.

O auto-scaler está **desativado por padrão** porque precisa de acesso privilegiado
ao Docker do host. Ative-o apenas se aceitar esse risco:

```bash
cd infra
docker compose --profile autoscaling up -d --build
docker compose logs -f autoscaler
```

Ele atua somente em serviços stateless, sobe após duas janelas de carga alta e
reduz após cinco janelas de baixa, com cooldown. Não cria imagens nem escala
PostgreSQL/observabilidade. Faça build inicial antes de ativá-lo. Para conferir:

```bash
docker compose ps
curl -s 'http://localhost:9090/api/v1/targets?state=active'
```

Compose roda em um único PC e não oferece tolerância à perda total da máquina.
O diretório `k8s/` contém apenas manifests de referência para um experimento
opcional em Kubernetes local; eles não são necessários para esta demonstração.
Veja docs/kubernetes-migration.md para o estado e as limitações desses manifests.

### Limites do ambiente local

Todos os componentes executáveis desta fase usam Docker Compose no PC: aplicações,
banco transacional, firewall, gateway, logs, métricas, dashboards e alertas. Não
há provisionamento de infraestrutura externa nem dependência de serviços gerenciados.

Réplicas permitem observar balanceamento e recuperação de falhas de containers,
mas não oferecem tolerância à perda do host. `edge-lb` é uma única entrada local,
e os bancos e componentes principais de observabilidade possuem instâncias únicas.
A execução e validação de uma futura arquitetura AWS devem ser tratadas como uma
fase separada; não são parte deste guia de instalação local.

## 5. Acessar e experimentar

As portas publicadas ficam vinculadas a `127.0.0.1`: são acessíveis pelo próprio host e não ficam automaticamente disponíveis para a LAN. O Zabbix Web usa a porta local `8082`; server, agent, MySQL do Zabbix e exporter PostgreSQL não publicam portas no host.

| Recurso | Endereço local | Uso |
|---|---|---|
| Aplicação principal | [http://localhost:8080](http://localhost:8080) | Entrada normal pelo firewall e gateway. |
| Gateway standby | [http://localhost:8090](http://localhost:8090) | Caminho alternativo manual; não é failover automático. |
| Grafana | [http://localhost:3001](http://localhost:3001) | Dashboards e consultas. Usuário padrão do exemplo: `admin`; senha: `GRAFANA_ADMIN_PASSWORD` configurada no arquivo local. |
| Prometheus | [http://localhost:9090](http://localhost:9090) | Métricas; `/targets` mostra a saúde dos alvos monitorados. |
| Alertmanager | [http://localhost:9093](http://localhost:9093) | Estado e encaminhamento configurado dos alertas. |
| Loki | [http://localhost:3100](http://localhost:3100) | API do armazenamento de logs; normalmente consulte por meio do Grafana. |
| Zabbix | [http://localhost:8082](http://localhost:8082) | Interface de alertas e disponibilidade; usuário `Admin`, senha `ZABBIX_ADMIN_PASSWORD`. |
| PostgreSQL (depuração) | `localhost:5433` | Acesso local para administração e diagnóstico; APIs conectam pela rede Docker. |
| cAdvisor | [http://localhost:8081](http://localhost:8081) | Métricas de containers. Não confundir com a porta interna 8081 do firewall. |
| node-exporter | [http://localhost:9100](http://localhost:9100) | Métricas do host. |

Para uma demonstração rápida, o banco inicial inclui os usuários fictícios `cliente1` a `cliente5`, com senha `teste123`. Use essas credenciais **somente no laboratório local** e troque-as antes de qualquer demonstração compartilhada. Nunca reutilize senhas pessoais.

### Funcionalidades disponíveis

O portal permite cadastro e login, consulta de saldo e perfil, transferências, pagamentos, extrato e comprovantes. O login Google só funciona quando as credenciais OAuth estão configuradas. A API Pix oferece rotas de gerenciamento de chaves e transferências, mas **o frontend ainda não possui uma tela própria de gerenciamento Pix**; veja [docs/pix-api.md](pix-api.md).

Para regras exatas de roteamento, métodos, payloads e autenticação, consulte as tabelas de rotas no [README principal](../README.md#rotas-do-firewall-e-do-api-gateway) e a [documentação Pix](pix-api.md).

## 6. Validar a instalação

Depois de iniciar a stack, volte à raiz do repositório:

```bash
cd ..
bash scripts/test-firewall.sh
bash scripts/test-network.sh
```

O primeiro script verifica respostas básicas do firewall, incluindo bloqueios de rotas internas e métodos HTTP. O segundo faz verificações mais amplas: endereçamento real das redes Docker, isolamento de `client_net` e `data_net`, resolução DNS, conectividade entre serviços, rotas públicas e alvos do Prometheus.

Os testes de rede iniciam containers temporários de diagnóstico e podem precisar baixar imagens auxiliares na primeira execução. Eles exigem Docker em funcionamento e a stack principal ativa.

A suíte do backend usa um PostgreSQL de teste descartável — não a base da demonstração:

```bash
docker compose -f infra/docker-compose.test.yml up --build \
  --abort-on-container-exit --exit-code-from backend-tests
docker compose -f infra/docker-compose.test.yml down -v
```

Execute esse comando a partir da raiz do repositório. A segunda linha remove o ambiente temporário de teste. Não altere as variáveis para apontar os testes ao banco da demonstração. Mais detalhes estão em [apps/backend/README.md](../apps/backend/README.md#testes).

## 7. Observabilidade

- **Métricas:** Prometheus coleta dados de frontend, APIs, host, containers e PostgreSQL via `postgres-exporter`. Abra `http://localhost:9090/targets` para identificar alvos ausentes ou indisponíveis. O exporter usa a role `prometheus_exporter` com `pg_monitor`, não a credencial `bank_app`.
- **Dashboards:** Grafana é servido em `http://localhost:3001` e recebe provisionamento da pasta `monitoring/grafana/provisioning`.
- **Alertas:** as regras ficam em `monitoring/prometheus/alert-rules.yml`; o Alertmanager usa a configuração existente em `monitoring/alertmanager`.
- **Logs:** Alloy descobre containers Docker e envia logs ao Loki; Grafana permite consultar linhas completas. PostgreSQL envia eventos operacionais de conexão, desconexão, espera por locks e checkpoints para stdout/stderr, sem ativar log de todas as instruções SQL, que poderia expor dados sensíveis. O Zabbix Agent 2 consulta o Loki e envia somente contagens agregadas dos últimos cinco minutos para alertar sobre erros críticos, falhas do banco, HTTP 5xx, falhas de autenticação, falhas transacionais e sinais de segurança. Prometheus não armazena linhas de log; ele monitora métricas.
- **Carga sintética:** o load-generator inicia automaticamente na stack Compose e gera tráfego; pode consumir CPU e memória enquanto a aplicação estiver ligada.

A existência de dashboards ou regras não significa que cada alerta esteja conectado a uma notificação externa. Consulte [docs/incidente-simulado.md](incidente-simulado.md) e [security/README.md](../security/README.md) para os cenários executados e limitações registradas.

### Zabbix: primeiro acesso

Abra [http://localhost:8082](http://localhost:8082) e entre com o usuário `Admin` e o valor configurado em `ZABBIX_ADMIN_PASSWORD`. Na primeira execução, `zabbix-bootstrap` troca a senha padrão e provisiona um host com itens e triggers. Se o host `Banco-Aurora-Logs` não aparecer, confira os logs com `docker compose logs zabbix-bootstrap` dentro de `infra/`.

O Zabbix monitora a disponibilidade de aplicações, proxies, exporters e componentes de observabilidade. Também conta as entradas recentes de logs no Loki e dispara alerta se nada for recebido por cinco minutos, diferenciando endpoint saudável de pipeline que efetivamente recebe dados. Para logs, consulta Loki e envia somente contagens numéricas — não linhas completas nem dados pessoais. Os logs completos permanecem no Loki. Se o banco transacional já tiver volume antigo, aplique `bash scripts/migrate-db.sh` após configurar `DB_EXPORTER_PASSWORD` no `.env` e antes de depender das métricas do exporter. Notificações externas por e-mail, SMS ou chat não estão configuradas automaticamente.

## 8. Comandos de operação

Execute estes comandos dentro de `infra/`, salvo quando indicado:

```bash
# Estado e configuração
docker compose ps
docker compose config --quiet

# Logs de componentes específicos
docker compose logs --tail=100 firewall gateway gateway-standby
docker compose logs --tail=100 auth-service accounts-api payments-service
docker compose logs --tail=100 db prometheus grafana loki alloy

# Validar configurações dos proxies
docker compose exec firewall nginx -t
docker compose exec gateway nginx -t
docker compose exec gateway-standby nginx -t

# Encerrar os containers sem apagar volumes
docker compose down
```

Para iniciar novamente após um `down`, use `docker compose up -d` (ou acrescente `--build` se as imagens locais precisarem ser reconstruídas).

## 9. Dados, volumes e migrações

A stack principal mantém dados em volumes, incluindo `db_data`, `prometheus_data`, `grafana_data`, `loki_data`, `alloy_data` e `zabbix_db_data`. Reiniciar ou parar containers não apaga automaticamente esses volumes.

**Atenção:** `docker compose down -v` é destrutivo para a stack principal: remove volumes e apaga dados persistidos do banco e da observabilidade. Não use como comando de limpeza habitual.

O MySQL do Zabbix é inicializado com `utf8mb4_bin`, collation exigida pelo Zabbix 7.4. Essa configuração do servidor se aplica à criação de um volume/database novo; mudar o `command` no Compose **não converte** automaticamente um `zabbix_db_data` antigo já inicializado. Se logs do Zabbix indicarem collation incompatível, faça backup do banco de configuração e siga o procedimento de conversão da versão do Zabbix antes de retomar a operação. Como alternativa, somente em uma instalação de laboratório descartável e após confirmar que nada precisa ser preservado, recrie apenas o volume de dados do Zabbix — nunca use `down -v` na stack inteira para corrigir isso.

Os scripts SQL de `db/init` são aplicados automaticamente quando o PostgreSQL inicializa um volume novo. Eles não são reaplicados automaticamente em volumes já inicializados. A migration `005_monitoring_role.sql` cria a role de leitura usada pelo exporter; em volume já existente, faça backup, atualize `infra/.env`, mantenha o banco ativo e execute `bash scripts/migrate-db.sh` a partir da raiz antes de iniciar a stack completa. Antes de migrar uma base existente, faça backup e consulte [security/README.md](../security/README.md#instalação-e-banco-existente) e `scripts/migrate-db.sh`. Alterar senhas no arquivo `.env` não muda por si só a senha já armazenada dentro de um banco inicializado.

### Backup e restauração do PostgreSQL

Execute estes scripts a partir da raiz do repositório, com o Compose principal ativo:

~~~bash
bash scripts/backup-db.sh
bash scripts/test-backup-restore.sh
~~~

O backup é gerado em formato PostgreSQL custom, validado com pg_restore --list,
guardado em backups/postgres/ com permissões restritas e retém sete arquivos
por padrão. A restauração de teste usa um banco temporário e não sobrescreve
o banco de demonstração. Os dumps estão ignorados pelo Git.

Para restaurar explicitamente um arquivo, confira primeiro o caminho e faça um
backup atual. O comando pede confirmação digitando RESTORE:

~~~bash
bash scripts/restore-db.sh backups/postgres/ARQUIVO.dump
~~~

A restauração substitui o schema/dados do banco configurado. Após concluí-la,
execute o smoke test e valide o conteúdo. Uma cópia no mesmo PC não protege
contra perda total do disco ou computador; para isso, copie os backups para
outra mídia local sob controle da equipe.

## 10. Diagnóstico

**A aplicação não abre**

1. Confirme que o Docker Engine está funcionando e que os containers foram iniciados: `cd infra && docker compose ps`.
2. Veja os logs do firewall, gateway e frontend: `docker compose logs --tail=100 firewall gateway frontend`.
3. Verifique se as portas usadas pelo Compose já estão ocupadas no host.
4. Teste a borda: `curl -i http://127.0.0.1:8080/firewall-health`.

**Um serviço fica reiniciando**

Consulte os logs do serviço e verifique a configuração antes de recriá-lo. Para o backend, confira `JWT_SECRET`, `DB_APP_PASSWORD`, `POSTGRES_DB` e se o banco está saudável. Não compartilhe valores de segredos ao pedir ajuda; compartilhe apenas o nome da variável e a mensagem sanitizada.

**O Grafana não mostra dados**

Abra Prometheus em `http://localhost:9090/targets`. Se um alvo estiver DOWN, confira o nome do job, a rede Docker e os logs do serviço/exporter correspondente. Consulte também os logs de `prometheus`, `alloy` e `loki`.

**O teste de rede falha**

Execute os scripts a partir da raiz do repositório e confirme que a stack principal está ativa e que `infra/.env` existe. O script pode baixar uma imagem auxiliar de curl; falhas de registry, DNS ou proxy podem impedir essa etapa.

**O acesso ao banco falha após alterar a senha no .env**

As variáveis são usadas no bootstrap do volume; um volume já inicializado conserva as credenciais registradas no PostgreSQL. Faça a rotação no próprio banco, atualize o ambiente e só então reinicie os serviços. Não apague o volume como tentativa de correção sem aceitar a perda de dados e ter um backup.

## 11. Limites de segurança e uso

- O ambiente usa HTTP porque foi projetado para execução local com portas presas ao loopback. Não exponha a stack diretamente na Internet.
- Antes de um uso remoto, configure domínio, TLS, certificados, firewall de host, proxies confiáveis e políticas de rede adequadas.
- O autoscaler está desativado por padrão. Quando habilitado, o acesso ao socket Docker concede poder elevado sobre o host; ative-o somente se compreender e aceitar esse risco.
- O gateway standby é uma alternativa manual; PostgreSQL permanece em instância única, sem failover automático.
- Os manifests Kubernetes são uma referência de migração e precisam de revisão e validação no cluster de destino.
- O projeto é didático; não representa certificação regulatória nem um sistema bancário apto para produção.

## 12. Documentação complementar

- [README principal e referência geral de rotas](../README.md)
- [Arquitetura e redes](architecture.md)
- [Segurança e hardening](../security/README.md)
- [Backend Python, dependências e testes](../apps/backend/README.md)
- [Firewall HTTP](../apps/firewall/README.md)
- [Autoscaler](../apps/autoscaler/README.md)
- [Zabbix, alertas de logs e exporter PostgreSQL](../monitoring/zabbix/README.md)
- [API Pix](pix-api.md)
- [Migração para Kubernetes](kubernetes-migration.md)
- [Incidente simulado e evidências](incidente-simulado.md)
- [Migração do backend Node para Python](backend-python-migration.md)
