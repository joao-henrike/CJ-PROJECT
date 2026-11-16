# Playbook — Internal Server Error 500 na página inicial

> **Gatilho:** `/` devolve 500, mas `/login.html`, `/tls-health` e `/api/*/health` devolvem 200. **Severidade inicial sugerida:** Média/alta se landing indisponível; APIs podem continuar funcionando. Ajuste conforme impacto real; não presumir causa só pelo sintoma. **Ambiente:** laboratório da `main` com HTTPS/Compose e operações fictícias.

## 1. Triagem e impacto

- Confirmar momento de início, SHA Git, serviços afetados, alcance (web, API, DB, monitoramento) e quem observou o problema.
- Separar **fatos**, **hipóteses** e **ação proposta**. Registrar resposta HTTP e erros concretos sem segredos.
- Não usar `docker compose down -v`, recriar banco ou regenerar senhas enquanto causa não estiver confirmada.

## 2. Hipóteses que precisam de teste

1. Arquivo `/app/public/index.html` sem permissão para o usuário Node não-root
2. Imagem desatualizada depois do `git pull`
3. Erro de arquivo estático/mount ou exceção Express

## 3. Coleta de evidências — somente leitura

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc ps frontend
for path in /tls-health / /login.html; do
  curl --noproxy '*' --silent -o /dev/null -w "$path HTTP %{http_code}\n" \
    "https://cjbank.com$path"
done
dc logs --tail=100 frontend
dc exec -T frontend node -e \
  "const f=require('fs');f.accessSync('/app/public/index.html',f.constants.R_OK);console.log('index.html legível')"
dc exec -T frontend node -e \
  "fetch('http://127.0.0.1:3000/').then(r=>console.log('Direto HTTP',r.status)).catch(console.error)"
```

Guarde logs/observações com data, commit e contexto mínimo; o resultado do comando pode conter informação interna. **Não envie tokens, CPF, senha ou dump de transações.**

## 4. Contenção e decisões

- Confirmar a mensagem `EACCES: permission denied, open '/app/public/index.html'` como causa, em vez de presumir problema Nginx.
- A correção já publicada no Dockerfile é `RUN chmod -R a+rX /app/public` antes de `USER node`. Não alterar arquivo para permissão 777.
- Não remover `USER node` nem desligar hardening para esconder o erro.
- Se o frontend estiver saudável mas a landing falhar, separar health do processo do acesso real ao HTML.

## 5. Recuperação proporcional à causa

Atualizar `main` sem descartar mudanças locais e reconstruir só o frontend com `dc up -d --build --no-deps frontend`. Não precisa reiniciar MariaDB, PostgreSQL ou Zabbix.

## 6. Validação de retorno

Container frontend com `/health` 200, leitura de index.html permitida, `/` HTTP 200 pela borda TLS, `/login.html` 200, Firefox Ctrl+Shift+R.

## 7. Encerramento e pós-incidente

Registrar impacto observado, causa demonstrada versus hipótese não confirmada, comando de correção, versões, status de serviços, teste de regressão, falhas residuais, rollback disponível e melhoria preventiva. Se relacionado a acesso indevido ou dado sensível, abrir [playbook de incidente de segurança](INCIDENTE_SEGURANCA.md) e preservar evidências antes de mudanças.

**Referências:** [frontend](../../apps/frontend/README.md), [Dockerfile](../../apps/frontend/Dockerfile), [runbook deploy](../runbooks/DEPLOY_ATUALIZACAO.md).