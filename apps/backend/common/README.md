# Biblioteca Python compartilhada — `aurora_common` e `aurora_testing`

> Aplicada pelos três serviços FastAPI: [Auth](../auth-service/README.md), [Accounts](../accounts-api/README.md), [Payments](../payments-service/README.md). Não é um quarto servidor HTTP independente.

## Contratos comuns por módulo

| Módulo | Responsabilidade |
| --- | --- |
| `aurora_common/asgi.py` | Instrumentação ASGI, rota normalizada, limite de body |
| `aurora_common/web.py` | Criação de apps FastAPI, middlewares, health e métricas |
| `aurora_common/security.py` | JWT HS256, validação de segredo, estado OAuth |
| `aurora_common/auth.py` | Extração/validação do contexto autenticado |
| `aurora_common/db.py` | Pool de conexões MariaDB com `asyncmy` |
| `aurora_common/dbcheck.py` | Espera/health do banco |
| `aurora_common/settings.py` | Base das variáveis Pydantic Settings |
| `aurora_common/metrics.py` | Registry e HTTP counters/histogramas Prometheus |
| `aurora_common/jsonlog.py` | Eventos estruturados, proteção de dados |
| `aurora_common/errors.py` | Erros e mapeamento de respostas seguras |
| `aurora_common/runtime.py` | Inicialização runtime |
| `aurora_common/durations.py`, `timefmt.py`, `netutil.py`, `validation.py` | Conversões, normalização e validação |
| `aurora_testing/data.py`, `metrics.py`, `tokens.py` | Fixtures e ferramentas de testes de domínio, métricas e token |

## Segurança e ciclo de vida

- JWT: `JWT_SECRET` forte, assinatura HS256, expiração configurada; não publicar claims e tokens completos.
- Logs: não colocar payloads de senhas, TOTP, dados de conta nem secrets no log estruturado.
- Pool DB deve abrir antes do serviço aceitar tráfego e fechar no shutdown; `wait_for_db` falha se DB indisponível.
- Métricas normalizam rota para evitar cardinalidade excessiva; labels e nomes devem permanecer compatíveis com Prometheus/Alertmanager.
- `HTTP 200 /health` verifica prontidão básica conforme implementação, não restauração completa do ledger nem processamento real de pagamentos.

## Alteração de contrato e testes

Modificar o pacote compartilhado impacta todos os serviços. Rode testes unitários/integrados das três APIs no Compose **de testes isolado** e verifique health/metrics depois do rebuild de todas as imagens dependentes.

Versões de FastAPI/Starlette/Pydantic são fixadas nos `requirements.txt` **de cada serviço**, não na biblioteca compartilhada isoladamente. Consulte [catálogo de versões](../../../docs/VERSOES_DEPENDENCIAS_MAIN.md), [runbook de deploy](../../../docs/runbooks/DEPLOY_ATUALIZACAO.md) e [runbook de testes](../../../docs/runbooks/VALIDACAO_TESTES.md).
