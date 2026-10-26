# Relatório de Incidente Simulado — Sprint 2

Documento de evidência técnica exigido pelo manual do projeto ("ao menos um
cenário de incidente simulado", seção 7) e pela unidade curricular Resposta
a Incidentes Cibernéticos (classificação, severidade, MTTD, MTTR, timeline,
resposta e recuperação).

Dois cenários foram desenhados, alinhados aos eventos recomendados no
documento do Cenário 1 — Banco ("indisponibilidade da API de
transferências" e "aumento incomum de tentativas de autenticação"). O
**Incidente 1 foi executado de ponta a ponta**, com Prometheus real
coletando métricas e avaliando o alerta — os números abaixo não são
estimativa. O **Incidente 2 (rajada de autenticações inválidas) continua sem medição ao vivo**:
a regra foi coberta por séries sintéticas com promtool, mas esse teste não
substitui requisições reais nem produz MTTD de produção. Foi adicionado também
um cenário automatizado separado de degradação de réplica (scripts/test-incident-replica-failure.sh);
ele mede MTTD/MTTR na execução e não deve ser confundido com o incidente de autenticação.
Consulte os resultados reais da CI antes de marcar qualquer cenário como aprovado.

---

## Incidente 1 — Indisponibilidade da API de transferências

| Campo | Valor |
|---|---|
| Classificação | Disponibilidade / Infraestrutura |
| Serviço afetado | `accounts-api` (contas, saldo, transferências, extrato, comprovantes) |
| Severidade | Crítica — serviço transacional principal indisponível |
| Método | Encerramento abrupto do processo (`kill -9`), simulando falha (crash, OOM-kill, node falho) |
| Detecção | Alerta Prometheus `ServicoIndisponivel` (`up == 0` por ≥30s) |
| Data/hora (UTC) | 2026-09-19, 14:57–14:58 |

### Timeline

| Horário (UTC) | Evento |
|---|---|
| 14:57:12.816 | **Baseline confirmado**: Prometheus reporta `up{job="accounts-api"}=1`; login e consulta de saldo funcionando (saldo cliente1 = R$ 5.000,00) |
| **14:57:12.995** | **T0 — Incidente iniciado**: processo do `accounts-api` derrubado |
| 14:57:18.0 | 1ª tentativa de scrape após a queda — Prometheus ainda sem amostra suficiente para avaliar a regra |
| 14:57:23.0 | `up{job="accounts-api"}` = 0 confirmado; alerta `ServicoIndisponivel` entra em estado **pending** |
| 14:57:23 – 14:57:48 | Alerta permanece em `pending`, aguardando a cláusula `for: 30s` da regra ser satisfeita |
| **14:57:53.214** | **Alerta transiciona para `firing`** |
| **14:57:53.230** | **MTTD = 40,2s** (T0 até o alerta disparar) |
| **14:57:53.236** | **T1 — Início da restauração**: processo do `accounts-api` reiniciado |
| 14:57:53.403 | Novo processo reconecta ao Postgres (evidência em log, anexo) |
| 14:57:58.264 | Prometheus ainda reporta `firing` (scrape seguinte ainda não refletiu a recuperação) |
| **14:58:03.290** | `up{job="accounts-api"}` volta a 1; alerta limpo (`resolvido`) |
| **14:58:03.314** | **MTTR = 10,1s** (T1 até a recuperação confirmada) · **Duração total do incidente = 50,3s** |
| 14:58:03.344 | Verificação pós-incidente: saldo cliente1 = R$ 5.000,00 — **idêntico ao baseline** |

### MTTD e MTTR — como foram medidos

- **MTTD** = tempo entre o processo cair (T0) e o alerta Prometheus mudar
  para `firing`. Não é "tempo até perceber que algo quebrou" de forma
  subjetiva — é uma consulta objetiva à API do Prometheus
  (`/api/v1/alerts`), repetida a cada 5s.
- **MTTR** = tempo entre o início do reinício (T1) e a confirmação, também
  via Prometheus, de que o serviço voltou (`up=1` e alerta limpo) — não
  apenas "o processo voltou a existir", mas "o sistema de monitoramento
  confirma a recuperação", que é o critério que importa operacionalmente.
- O `for: 30s` da regra `ServicoIndisponivel` é a maior parcela do MTTD
  (~30 dos 40,2s). Isso é uma escolha de design: um `for` curto detecta mais
  rápido, mas aumenta o risco de alertas por instabilidade momentânea
  (ex.: um deploy, uma reinicialização programada). 30s foi escolhido como
  equilíbrio; a régua de decisão fica registrada aqui para a banca.

### Causa raiz e impacto

Causa: falha abrupta do processo do serviço (simulada via `kill -9`, análoga
a um crash por exceção não tratada, OOM-kill do orquestrador ou falha de
nó). Impacto: durante os 50,3s, `GET /balance/me`, `GET /transactions`,
`GET /lookup`, `POST /transfers` e `POST /payments/create` (que depende do
accounts-api) ficaram indisponíveis. `auth-service` e `portal` permaneceram
no ar — um cliente conseguia logar, mas não movimentar a conta.

### Resposta e recuperação

Ação tomada: reinício do processo. Em produção (Docker), a política
`restart: unless-stopped` já configurada em `infra/docker-compose.yml`
faria isso **automaticamente**, sem intervenção manual — o MTTR real em
produção tende a ser ainda menor que os 10,1s medidos aqui, já que não
haveria o delay de um humano/script decidir reiniciar.

### Verificação de integridade

O saldo da conta de teste foi conferido antes e depois do incidente:
**R$ 5.000,00 → R$ 5.000,00**, sem alteração. Como as transferências usam
transação atômica com `SELECT ... FOR UPDATE` (ver `docs/architecture.md`),
nenhuma operação ficou "pela metade" — ou ela não foi nem tentada (serviço
fora do ar retorna erro de conexão ao cliente, que pode tentar de novo), ou
foi concluída por completo antes da queda. Não houve corrupção de dado.

### Lições e recomendações (para o registro de riscos do Sprint 2)

1. **`for: 30s` é a maior fatia do MTTD** — se o apetite de risco do "banco"
   exigir detecção mais rápida que ~40s, a regra precisa ser revisada
   (trade-off com falsos positivos, ver acima).
2. **MTTR medido (10,1s) depende de reinício automático.** Sem a política
   `restart: unless-stopped` do Docker Compose, o MTTR real dependeria de
   alguém ver o alerta e agir — potencialmente minutos, não segundos. Isso
   é risco a registrar: "dependência de resposta automática, sem
   on-call/runbook humano definido".
3. **Nenhum alerta chega a lugar nenhum de verdade** — o Alertmanager está
   configurado com um receiver "log" (ver `security/README.md`); ninguém é
   avisado fora do próprio Prometheus/Grafana. Risco já documentado, este
   incidente é evidência concreta do impacto prático disso.

---

## Incidente 2 — Pico de autenticações maliciosas (força bruta / credential stuffing)

| Campo | Valor |
|---|---|
| Classificação | Segurança / Autenticação |
| Serviço afetado | `auth-service` |
| Severidade | Alta — indício de tentativa de comprometimento de conta |
| Método | Rajada de tentativas de login malsucedidas contra um titular real |
| Detecção esperada | Alerta Prometheus `PicoDeAutenticacoesMalsucedidas` (`rate(...) > 0.5/s` por ≥1min) |
| Status | **Regra coberta por promtool; execução live e MTTD ainda pendentes** — ver nota de transparência abaixo |

### Nota de transparência

O teste monitorando/prometheus/alert-tests.yml confirma que a regra reage
a uma série sintética sustentada, mas não mede processamento real de bcrypt,
latência nem MTTD ao vivo. Não vou tratar a taxa calculada pelo promtool
como resultado de um ataque ou incidente real. A execução manual abaixo continua
disponível no laboratório; registre os tempos reais antes de substituir esta
nota. O script scripts/test-incident-replica-failure.sh testa a **perda de
réplica** como cenário separado.

### Como reproduzir (no ambiente Docker do projeto)

```bash
cd infra
docker compose up -d
# gera 48 tentativas de login malsucedidas contra um titular real
for batch in 1 2 3 4 5 6 7 8; do
  for i in 1 2 3 4 5 6; do
    curl -s -o /dev/null -X POST http://localhost:8080/api/auth/login \
      -H "Content-Type: application/json" \
      -d "{\"username\":\"cliente2\",\"password\":\"tentativa_$batch$i\"}" &
  done
  wait
done
# acompanhe em tempo real:
#   Prometheus  -> http://localhost:9090/alerts (PicoDeAutenticacoesMalsucedidas)
#   Grafana     -> painel "Tentativas de login malsucedidas"
```

### Comportamento esperado (baseado na regra, não medido ao vivo)

A regra é `sum(rate(bank_login_attempts_total{result="failure"}[5m])) > 0.5`
por `for: 1m`. Uma rajada de ~48 tentativas concentradas em poucos segundos
eleva a taxa instantânea bem acima de 0,5/s; a maior parte do tempo até
disparar deve vir do `for: 1m` da regra — ou seja, MTTD esperado próximo de
60-70s. **Isso é uma previsão analítica, a ser confirmada com o número real
de vocês** — é exatamente esse número real que deve substituir esta seção
quando reproduzido.

### Resposta recomendada (independente do MTTD medido)

- Curto prazo: o próprio alerta já serve de gatilho para um humano revisar
  os logs (`{service="auth-service", event="login_attempt", result="failure"}`
  no Loki) e decidir se bloqueia a conta ou o IP temporariamente.
- Estrutural (já registrado como gap conhecido em `security/README.md`):
  não há rate limiting em `/login`. Este incidente é o argumento prático
  para priorizar isso — sem rate limiting, o sistema *detecta* o ataque mas
  não o *impede*.

---

---

## Cenário adicional automatizado — Réplica de accounts-api degradada

Este teste é separado do Incidente 2 de autenticação. O comando
~~~bash
bash scripts/test-incident-replica-failure.sh
~~~
interrompe uma réplica de accounts-api, espera o Prometheus detectar uma réplica
saudável a menos, aguarda o alerta ServicoComReplicasDegradadas, inicia a réplica
novamente, confirma a recuperação do endpoint e espera o alerta resolver.

**Estado:** script integrado à CI; MTTD/MTTR ainda não são reportados aqui,
porque dependem de uma execução completa e verde do teste. Copie a saída real
da CI/terminal e adicione-a à timeline antes de alegar sucesso. Em caso de
falha do script, o trap tenta iniciar novamente a réplica interrompida.

## Evidência bruta

- `evidence/incidente-01-indisponibilidade-accounts-api/timeline-bruto.log`
  — log completo, timestampado, gerado pelo script de simulação
- `evidence/incidente-01-indisponibilidade-accounts-api/accounts-api-antes-do-kill.log`
- `evidence/incidente-01-indisponibilidade-accounts-api/accounts-api-apos-restart.log`
  — mostra a reconexão ao banco em `14:57:53.403Z`, 167ms depois do reinício
