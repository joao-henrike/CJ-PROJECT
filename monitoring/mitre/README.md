# Integração MITRE ATT&CK (opcional)

O perfil principal em `infra/docker-compose.yml` **não depende** de `mitre-receiver` nem de credenciais MITRE para iniciar o Alertmanager. Ele mantém os alertas na interface local, sem notificação externa. A integração abaixo é um *overlay*, não uma parte obrigatória do boot.

## Preparar a integração

1. Gere um segredo privado e **não versionado** em `monitoring/mitre/secrets/alertmanager-token`, com permissões `0600`.
2. No arquivo local `monitoring/mitre/.env`, configure `MITRE_WEBHOOK_TOKEN` com **exatamente o mesmo valor**. Ambos os caminhos são ignorados pelo Git.
3. Verifique que o overlay compartilha `observability_net` do Compose principal (sem nome de rede hardcoded), e que o token corresponde em ambos os lados.
4. Para operar o perfil opcional, sempre informe os dois arquivos Compose, nesta ordem, a partir da raiz do projeto:

```bash
docker compose --env-file infra/.env \\
  -f infra/docker-compose.yml \\
  -f monitoring/mitre/compose.mitre.yml config --quiet

docker compose --env-file infra/.env \\
  -f infra/docker-compose.yml \\
  -f monitoring/mitre/compose.mitre.yml up -d --build
```

O overlay monta a configuração `monitoring/alertmanager/alertmanager.mitre.yml` e o token no Alertmanager, adicionando o `mitre-receiver`. Sem o overlay, o receiver não é esperado e o token não é exigido. A rota extra MITRE recebe alertas por webhook autenticado, mas não envia avisos por e-mail ou aplicativo. **Não publique a porta do receptor externamente** sem controles adicionais.

## Verificar

```bash
curl -fsS http://127.0.0.1:8097/health
docker compose --env-file infra/.env \\
  -f infra/docker-compose.yml -f monitoring/mitre/compose.mitre.yml \\
  ps alertmanager mitre-receiver
```

Se o receptor não iniciar, valide primeiro o arquivo de token, o `MITRE_WEBHOOK_TOKEN` e a resolução DNS de `mitre-receiver` pela `observability_net`. Não utilize `docker compose down -v` para diagnosticar; isso removeria volumes de demonstração.
