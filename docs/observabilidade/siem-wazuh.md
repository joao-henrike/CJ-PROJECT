# SIEM — Wazuh no CJ Bank

## Objetivo e arquitetura

O Wazuh é a camada SIEM/XDR do CJ Bank. O núcleo é containerizado e usa três serviços oficiais, fixados na versão 4.14.11: Wazuh Manager (ingestão, decodificação, correlação e regras), Wazuh Indexer (armazenamento e pesquisa) e Wazuh Dashboard (console de investigação e gestão de agentes).

O SIEM usa somente a rede observability_net. Não participa das redes bank_net ou data_net, não recebe acesso ao MariaDB e não monta o Docker socket. O Dashboard é publicado somente em 127.0.0.1:5602; a porta HTTPS 443 do CJ Bank permanece reservada ao tls-edge. As portas de enrollment e comunicação do agente são publicadas apenas em loopback.

O Alloy continua enviando logs Docker ao Loki. O agente Wazuh instalado no host lê os mesmos arquivos JSON do Docker e os envia ao Manager. Assim, Loki preserva a investigação operacional dos logs brutos e Wazuh executa correlação/detecção e mantém alertas indexados.

## Requisitos

A documentação oficial do Wazuh recomenda, para uma implantação single-node, pelo menos 4 vCPU, 8 GB de RAM e 50 GB de disco. O Indexer também exige vm.max_map_count=262144 no kernel Linux. O perfil SIEM é opcional e não inicia junto com o stack normal.

```bash
sudo sysctl -w vm.max_map_count=262144
```

Para persistir em Linux, crie /etc/sysctl.d/99-wazuh.conf com vm.max_map_count=262144 e aplique sudo sysctl --system. Em WSL2, ajuste o kernel da distribuição usada pelo Docker.

## Bootstrap e inicialização

Pré-requisitos: Docker Compose v2, OpenSSL, Python 3 e infra/.env preenchido com os segredos já usados pelo CJ Bank.

```bash
cd "$(git rev-parse --show-toplevel)"
bash scripts/bootstrap-siem.sh
bash scripts/up-siem.sh
```

O bootstrap gera segredos aleatórios locais, hashes bcrypt para os usuários internos do Indexer e certificados TLS usando o gerador oficial Wazuh. Os arquivos gerados em infra/siem/.env, internal_users.yml, wazuh.yml e wazuh_indexer_ssl_certs/ são locais e não devem ser versionados. Não apague esses arquivos nem os volumes para reiniciar o SIEM.

Dashboard local: https://localhost:5602. O certificado é interno/autoassinado; importe a CA gerada no navegador somente se necessário para validar TLS. As credenciais iniciais ficam em infra/siem/.env, com permissão restrita.

## Agente do host e coleta de logs

O Manager não monta o Docker socket nem tenta ler o filesystem do host. Para coletar logs Docker e telemetria do host, instale o agente Wazuh no host que executa o Docker. O arquivo de referência está em infra/siem/agent/ossec.conf.

O agente deve conectar ao Manager em 127.0.0.1:1514/TCP, enrolar em 127.0.0.1:1515/TCP e ter permissão somente de leitura para /var/lib/docker/containers/*/*-json.log. Mescle os blocos do arquivo de referência com a configuração existente; não substitua cegamente uma configuração de agente já em produção.

Os listeners ficam em loopback por padrão. Para agentes em outra máquina, altere conscientemente os binds para um endereço privado, limite a origem por firewall/VPN e configure certificados/nomes de host adequados antes de expor as portas.

## Regras locais

As regras CJ Bank ficam em infra/siem/rules/local_rules.xml e cobrem sinais de falhas repetidas de autenticação, possível brute force, traversal e sondagem de arquivos sensíveis, padrões comuns de SQL injection, falhas de validação JWT e negações de controle de acesso.

As regras são heurísticas sobre texto de log, não prova de ataque. Ajuste os padrões ao formato real emitido por cada serviço e teste com wazuh-logtest antes de elevar severidade ou ativar resposta automática. Nenhuma resposta ativa ou bloqueio automático é habilitado por padrão.

## Integração com a observabilidade existente

- Alloy → Loki: preserva logs operacionais brutos, com labels de projeto/serviço.
- Wazuh Agent → Manager → Indexer: aplica regras e indexa eventos/alertas de segurança.
- Wazuh Dashboard: investigação de alertas, inventário, SCA, FIM e vulnerabilidades.
- Prometheus/cAdvisor: continuam monitorando disponibilidade e consumo dos containers SIEM.
- Wazuh Manager → Alertmanager API → mitre-receiver: eventos correlacionados de nível 8+ entram no mesmo pipeline de alertas e enriquecimento MITRE ATT&CK.
- Grafana: recebe um datasource OpenSearch chamado Wazuh SIEM, com o usuário grafana_siem_reader e papel readall, para consultar wazuh-alerts-4.x-* sem reutilizar a conta admin. O Dashboard Wazuh continua disponível para gestão de agentes e investigação detalhada. Não confunda logs no Loki com alertas correlacionados do Wazuh.

## Validação funcional obrigatória

Não declare o SIEM operacional só porque os containers estão Up. Valide:

```bash
docker compose --env-file infra/.env --env-file infra/siem/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.siem.yml \
  -f infra/docker-compose.security.yml --profile siem ps

curl -kfsS https://localhost:5602/app/login >/dev/null

docker compose --env-file infra/.env --env-file infra/siem/.env \
  -f infra/docker-compose.yml -f infra/docker-compose.siem.yml \
  exec wazuh.manager /var/ossec/bin/wazuh-control status
```

Depois do enrollment do agente, confirme-o como Active no Dashboard, gere eventos de teste autorizados, confira os alertas no Wazuh e compare os mesmos logs no Loki. Registre resultados, timestamps e evidências em evidence/. Até executar esses passos no host real, a integração está configurada no repositório, mas não validada em runtime.

## Limitações e próximos passos

- Implantação single-node: sem HA do Manager/Indexer.
- O agente do host é etapa separada; o Compose não instala software no host.
- Alertmanager não envia e-mail/webhook externo por padrão; a integração SIEM→Alertmanager→MITRE é interna ao Compose. Configure destinos externos somente com credenciais e políticas aprovadas.
- O SIEM não substitui trilhas de auditoria transacionais da aplicação nem controles antifraude.
- Planejar retenção, snapshots/backup do Indexer, RBAC de analistas, exportação de evidências e revisão de regras antes de produção.
