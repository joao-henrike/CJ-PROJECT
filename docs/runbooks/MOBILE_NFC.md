# Runbook — aplicativo Expo/React Native, rede HTTPS e NFC

**Escopo:** ambiente de desenvolvimento mobile, **não homologação de pagamentos reais**. O dispositivo tem DNS/CA próprios; `127.0.0.1` no telefone é o próprio aparelho, não o host Kali.

## Stack e versões declaradas

- Expo `~58.0.21`, React Native `^0.88.1`, React `^19.3.1`, `react-native-nfc-manager:4.1.0`.
- `apps/mobile/Dockerfile` usa `node:22-bookworm-slim`; profile Compose `mobile` expõe Metro `8081`, variável `MOBILE_DEV_BIND_ADDRESS`.
- `EXPO_PUBLIC_API_URL` exige **somente origem HTTPS** (sem caminho/query/credenciais), validada por `api-endpoint.js`; release Android proíbe cleartext; debug permite HTTP Metro mas API bancária permanece HTTPS.
- NFC exige development build nativo e hardware compatível: Expo Go não incorpora o módulo; o stub Web `nfc-api.web.js` não equivale a leitura NFC do aparelho.

## Preparação e inicialização

1. Garantir backend e TLS funcionais primeiro (ver [REDE_HTTPS.md](REDE_HTTPS.md)).
2. Escolher endereço HTTPS alcançável pelo aparelho e certificado cujo SAN/CA sejam aceitos no dispositivo; **não expor portas à LAN sem regras de firewall e autorização**.
3. Revisar `infra/.env` para `EXPO_PUBLIC_API_URL`, `MOBILE_DEV_BIND_ADDRESS` e `EXPO_TOKEN` (opcional, túnel Expo).
4. Ativar perfil mobile no mesmo projeto Compose:

```bash
cd "$(git rev-parse --show-toplevel)" || exit 1
test -s infra/.env || exit 1
dc() {
  sudo docker compose --profile https --env-file infra/.env \
    -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
    -f infra/docker-compose.security.yml "$@"
}
dc --profile mobile config --quiet
dc --profile mobile up -d --build mobile
dc --profile mobile logs --tail=80 mobile
```

O `dc` acima mantém `--profile https` e adiciona `--profile mobile`; conferir compatibilidade Compose em uso. Para build e execução NFC, siga [apps/mobile/README.md](../../apps/mobile/README.md) e `eas.json` (development, preview, production).

## Verificação e limites

- Login/registro, sessão segura, lista de contas, pagamentos fictícios via API HTTPS.
- Verifique certificado no aparelho e proibição de HTTP API; não usar `-k`/trust-all.
- NFC: permissões Android/iOS, leitura/gravação NDEF e confirmação explícita com conta fictícia. Dados NFC não equivalem a pagamento real.
- Segurança e privacidade: não imprimir JWT, credenciais, payloads de transação ou chaves; testar em dispositivo autorizado e desenvolvimento isolado.
- Para erro de SDK/plugin/Metro, confira lockfile npm, pacote nativo, logs e certificados antes de alterar firewall.

Ver [Playbook de mobile](../playbooks/MOBILE_HTTPS_NFC.md), [catálogo de versões](../VERSOES_DEPENDENCIAS_MAIN.md).
