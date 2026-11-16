# Playbook — Site HTTPS indisponível ou erro 502/503

> **Gatilho:** Firefox falha ao abrir https://cjbank.com, TLS/HTTP 502/503, erro de certificado ou página em branco. **Severidade inicial sugerida:** Alta para indisponibilidade da entrada web; moderada se somente endpoint opcional falhou. Ajuste conforme impacto real; não presumir causa só pelo sintoma. **Ambiente:** laboratório da `main` com HTTPS/Compose e operações fictícias.

## 1. Triagem e impacto

- Confirmar momento de início, SHA Git, serviços afetados, alcance (web, API, DB, monitoramento) e quem observou o problema.
- Separar **fatos**, **hipóteses** e **ação proposta**. Registrar resposta HTTP e erros concretos sem segredos.
- Não usar `docker compose down -v`, recriar banco ou regenerar senhas enquanto causa não estiver confirmada.

## 2. Hipóteses que precisam de teste

1. DNS local/CA inválida ou porta 443 ocupada
2. TLS-edge fora do ar, firewall ou gateway indisponíveis
3. API/frontend unhealthy ou DNS entre redes Docker
4. Falha exclusiva no HTML index (veja playbook HTTP 500)

## 3. Coleta de evidências — somente leitura

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
getent ahostsv4 cjbank.com | head -1
sudo ss -ltnp | grep ':443 ' || true
dc ps tls-edge firewall gateway gateway-standby frontend auth-service accounts-api payments-service
for p in /tls-health / /login.html /api/auth/health /api/accounts/health /api/payments/health; do
  curl --noproxy '*' --silent --show-error -o /dev/null \
    -w "$p HTTP %{http_code}\n" "https://cjbank.com$p"
done
dc logs --tail=80 tls-edge firewall gateway frontend
```

Guarde logs/observações com data, commit e contexto mínimo; o resultado do comando pode conter informação interna. **Não envie tokens, CPF, senha ou dump de transações.**

## 4. Contenção e decisões

- Diferenciar erro TLS/DNS da camada HTTP: `/tls-health` 200 e `/` 500 não é falha da CA.
- Se gateway retorna 502 e o frontend direto falha, investigar logs do frontend antes de reiniciar proxy.
- Se cert está inválido, revisar SAN e trust; renovar somente pelo script `up-cjbank-local.sh` após registrar estado.
- Não mexer nas portas e nos volumes de MariaDB se APIs/DB estão healthy.

## 5. Recuperação proporcional à causa

Após identificar e corrigir a dependência concreta, reiniciar/recriar só o serviço afetado com os mesmos overlays; para alterar CA/SAN usar `bash scripts/up-cjbank-local.sh`. Se mudar imagem frontend, `dc up -d --build --no-deps frontend` e testes da landing.

## 6. Validação de retorno

DNS 127.0.0.1; cadeia CA e hostname válidos; TLS/landing/login/healths 200, Firefox sem alerta; logs sem novos 5xx. Fazer um login fictício em ensaio separado se necessário.

## 7. Encerramento e pós-incidente

Registrar impacto observado, causa demonstrada versus hipótese não confirmada, comando de correção, versões, status de serviços, teste de regressão, falhas residuais, rollback disponível e melhoria preventiva. Se relacionado a acesso indevido ou dado sensível, abrir [playbook de incidente de segurança](INCIDENTE_SEGURANCA.md) e preservar evidências antes de mudanças.

**Referências:** [TLS](../../apps/tls-edge/README.md), [gateway](../../apps/gateway/README.md), [runbook de rede](../runbooks/REDE_HTTPS.md), [frontend HTTP500](FRONTEND_HTTP500.md).