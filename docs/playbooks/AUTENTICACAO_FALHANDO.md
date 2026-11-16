# Playbook — Login, sessão, JWT, Google ou MFA indisponíveis

> **Gatilho:** Cadastro/login não funciona, JWT 401/403 inesperado, MFA incapaz de validar, OAuth Google falha. **Severidade inicial sugerida:** Alta quando login local falha; média para Google OAuth opcional desabilitado. Ajuste conforme impacto real; não presumir causa só pelo sintoma. **Ambiente:** laboratório da `main` com HTTPS/Compose e operações fictícias.

## 1. Triagem e impacto

- Confirmar momento de início, SHA Git, serviços afetados, alcance (web, API, DB, monitoramento) e quem observou o problema.
- Separar **fatos**, **hipóteses** e **ação proposta**. Registrar resposta HTTP e erros concretos sem segredos.
- Não usar `docker compose down -v`, recriar banco ou regenerar senhas enquanto causa não estiver confirmada.

## 2. Hipóteses que precisam de teste

1. JWT_SECRET fraco/trocado ou horário/expiração
2. MariaDB indisponível ou usuário/senha de aplicativo incompatíveis
3. Rate limiting na firewall (`429`)
4. Google OAuth não configurado, callback local não autorizado pelo provedor
5. MFA_ENCRYPTION_KEY derivada de JWT_SECRET e modificada

## 3. Coleta de evidências — somente leitura

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps auth-service accounts-api db firewall
dc logs --tail=120 auth-service accounts-api firewall
curl --noproxy '*' -fsS https://cjbank.com/api/auth/health
curl --noproxy '*' -fsS https://cjbank.com/api/accounts/health
git check-ignore -q infra/.env && echo 'env ignorado no Git'
stat -c 'perm: %a %n' infra/.env
```

Guarde logs/observações com data, commit e contexto mínimo; o resultado do comando pode conter informação interna. **Não envie tokens, CPF, senha ou dump de transações.**

## 4. Contenção e decisões

- Classificar 401 (autenticação), 403 (autorização), 429 (limite), 422 (payload) e 500 (serviço).
- Não imprimir JWT, password, TOTP, client secret, logs de payload nem registros pessoais.
- Confirmar se alguma rotação de JWT/credenciais ocorreu após criar os volumes e se o Google está habilitado por configuração.
- Se houver suspeita de credencial comprometida, seguir playbook de segurança antes de trocar tokens sem preservar evidências.

## 5. Recuperação proporcional à causa

Restaurar configuração aprovada e valores estáveis; resolver MariaDB/serviço; planejar rotação de tokens e migração MFA antes de alterar segredos. Para OAuth, configurar callback permitido no provedor, sem presumir acesso público a cjbank.com.

## 6. Validação de retorno

Registro/login local fictício, sessão e renovação/expiração esperadas, autorização de contas, MFA conforme configuração, métricas e logs sem secretos.

## 7. Encerramento e pós-incidente

Registrar impacto observado, causa demonstrada versus hipótese não confirmada, comando de correção, versões, status de serviços, teste de regressão, falhas residuais, rollback disponível e melhoria preventiva. Se relacionado a acesso indevido ou dado sensível, abrir [playbook de incidente de segurança](INCIDENTE_SEGURANCA.md) e preservar evidências antes de mudanças.

**Referências:** [auth-service](../../apps/backend/auth-service/README.md), [acessos](../runbooks/ACESSOS_E_SEGREDOS.md), [segurança](INCIDENTE_SEGURANCA.md).