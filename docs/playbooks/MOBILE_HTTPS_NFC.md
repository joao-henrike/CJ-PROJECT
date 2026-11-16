# Playbook — Mobile não conecta à API HTTPS ou NFC não funciona

> **Gatilho:** observar o sintoma descrito no título. **Impacto potencial:** Afeta app demonstrativo; normalmente não afeta portal web/ledger, salvo erro backend compartilhado. Não alterar produção ou dados de terceiros; este é um laboratório em Docker Compose.

## 1. Triagem factual e acionamento

Registrar horário, SHA `main`, projeto Compose, serviços atingidos e erro exato, sem expor credenciais. Separar fatos do que ainda é hipótese.

## 2. Hipóteses a testar

- `EXPO_PUBLIC_API_URL` usa `localhost` do telefone ou hostname sem DNS no aparelho
- CA de laboratório não é confiável no dispositivo ou SAN não corresponde ao host
- Metro indisponível na porta 8081 ou profile mobile não habilitado
- NFC requer development build nativo, mas foi utilizado Expo Go ou stub Web
- Permissões Android/iOS e plugin de rede nativo não correspondem ao build atual

## 3. Coleta de evidências (somente leitura)

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc --profile mobile ps mobile auth-service accounts-api
dc --profile mobile logs --tail=120 mobile
curl --noproxy '*' -fsS https://cjbank.com/api/auth/health
grep -nE 'EXPO_PUBLIC_API_URL|MOBILE_DEV_BIND_ADDRESS|HTTPS_' infra/.env.example
grep -nE 'usesCleartextTraffic|networkSecurityConfig|NFC' \
 apps/mobile/app.json apps/mobile/plugins/withCjNetworkSecurity.js
```

Antes de ações corretivas, preservar logs e registrar se o problema continua reproduzível. Não compartilhar dumps brutos de credenciais, sessões ou transações.

## 4. Contenção proporcional

Não flexibilizar a validação HTTPS, não expor API publicamente e não registrar credenciais de app. Se teste NFC gerar pagamento fictício, usar dados de teste/autorização explícita.

## 5. Recuperação controlada

Corrigir URL HTTPS acessível pelo aparelho e SAN/CA adequados, validar profile Expo, reconstruir development client nativo quando plugin mudar e retestar NFC em hardware autorizado. Não usar `curl -k`, trust-all nem HTTP para a API bancária.

## 6. Critérios de retorno

Conexão TLS válida no dispositivo, login fictício com sessão segura, fluxos web e mobile compatíveis, NFC NDEF validado no development build, APIs não aceitam cleartext.

## 7. Comunicação e encerramento

Informar impacto, hipótese confirmada/descartada, ação aplicada, resultado de testes, tempo de indisponibilidade e pendências; atualizar runbook e registrar regressão. Em suspeita de comprometimento, seguir [INCIDENTE_SEGURANCA.md](INCIDENTE_SEGURANCA.md) antes de apagar ou sobrescrever evidências.

**Referências:** [Mobile](../../apps/mobile/README.md), [runbook mobile](../runbooks/MOBILE_NFC.md), [TLS-edge](../../apps/tls-edge/README.md).