# CJ-PROJECT — HTTPS local, CA privada e clientes mobile

> **Atualizado:** 14/11/2026. **Fonte principal e comandos validados:** [HTTPS local cjbank.com](../HTTPS_LOCAL_CJBANK.md).
>
> **Modo web preferido do laboratório no Debian:** `https://cjbank.com` → `127.0.0.1:443`, resolução local via `/etc/hosts`. Este domínio não foi registrado nem publicado pelo projeto. **Modo legado opcional:** `https://localhost:8443`, dependendo de `infra/.env`.

## Visão geral da borda HTTPS

```text
Firefox no Debian (CA local confiável)
  └── https://cjbank.com (127.0.0.1:443)
        └── tls-edge:443 [terminação TLS, server.crt/server.key]
              └── firewall:8082 [HTTP entre containers]
                    └── gateway:80 [rotas e balanceamento]
                          ├── frontend:3000
                          ├── auth-service:3000
                          ├── accounts-api:3000
                          └── payments-service:3000
```

O `tls-edge` faz terminação TLS; **não existe mTLS entre containers**. O overlay de Compose `infra/docker-compose.https.yml` remove as portas HTTP `8080/8090` da borda no host, mantendo o tráfego interno; `infra/docker-compose.security.yml` ativa hardening, rotação de logs e limites de recursos. Exige Docker Compose 2.24+ para `!override`.

## Instalação local automática (web)

Na raiz do repositório, como usuário normal, com `infra/.env` já configurado:

```bash
git status -sb
git pull --ff-only origin main
bash scripts/up-cjbank-local.sh
curl --noproxy '*' -I https://cjbank.com
```

O script configura `/etc/hosts`, `HTTPS_BIND_ADDRESS=127.0.0.1`, `HTTPS_PORT=443`, `PORTAL_BASE_URL=https://cjbank.com` e `GOOGLE_CALLBACK_URL=https://cjbank.com/api/auth/google/callback`; cria backup privado de `infra/.env`, preserva volumes/segredos, emite certificado de servidor com SAN para o domínio quando necessário, configura CA no Debian e perfis Firefox existentes, inicia a stack e valida rotas HTTPS. Não requer **importação manual** de CA no Firefox para perfis suportados, mas exige privilégios sudo nas operações de confiança do sistema. Reinicie o navegador se já estava aberto.

O certificado da CA privada é instalado somente na máquina de desenvolvimento. Para operar em outra máquina, não basta digitar `cjbank.com`: a resolução local e a confiança não são propagadas. Não exponha a porta 443 para redes externas.

Para iniciar no modo **legado** localhost/8443, configure esses valores em `infra/.env`:

```dotenv
HTTPS_BIND_ADDRESS=127.0.0.1
HTTPS_PORT=8443
PORTAL_BASE_URL=https://localhost:8443
GOOGLE_CALLBACK_URL=https://localhost:8443/api/auth/google/callback
```

Depois rode `bash scripts/up-https.sh`. **Não** presuma que o modo legado e `cjbank.com:443` coexistam no mesmo container; a porta efetiva depende do `.env`.

## Certificados, DNS e renovação

Arquivos não versionados: `infra/.local-ca/ca.crt` (certificado público da CA), `ca.key` (**chave privada**, nunca compartilhar), `server.crt` e `server.key` (certificado/chave TLS), `leaf.ext` (SANs). O certificado de servidor dura **60 dias**; não existe agendador independente de renovação comprovado. `up-cjbank-local.sh` reutiliza CA existente, reemite o leaf se estiver ausente, não incluir o hostname, não validar na CA ou vencer em até sete dias, e recria o TLS-edge para recarregá-lo.

O algoritmo de checagem usa `openssl verify -CAfile ... -verify_hostname cjbank.com`; **não** confiar isoladamente na saída de `openssl x509 -checkhost` para detectar falhas. Verificações:

```bash
cd ~/Projects/CJ-PROJECT
getent ahostsv4 cjbank.com | head
openssl verify -CAfile infra/.local-ca/ca.crt \
  -verify_hostname cjbank.com infra/.local-ca/server.crt
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt \
  -verify_hostname cjbank.com infra/.local-ca/server.crt
curl --noproxy '*' -fsS https://cjbank.com/tls-health
curl --noproxy '*' -I https://cjbank.com
```

Esperado: `127.0.0.1`, dois resultados `OK`, `tls-ok` e HTTP 200. Evite `curl -k`; ele esconderia o erro de certificado que precisamos detectar.

Para diagnosticar trust store do Debian, `scripts/trust-dev-ca.sh` utiliza **`sudo /usr/sbin/update-ca-certificates --fresh`** no Debian e atualiza perfis Firefox/NSS existentes. O alerta `rehash: skipping ca-certificates.crt, it does not contain exactly one certificate` é normal para o bundle consolidado. O falso erro `TLS-edge nao ficou pronto` foi corrigido separando saúde TLS de confiança local.

## Mobile e Expo: contexto separado

O domínio `cjbank.com` deste guia é **somente local no Debian**: um celular na rede não consegue acessá-lo automaticamente. O projeto mantém `EXPO_PUBLIC_API_URL=https://IP_LAN:8443` como exemplo para *desenvolvimento mobile separado*, com endpoint HTTPS exposto somente à rede de teste controlada e certificado SAN para o IP. O app valida HTTPS e rejeita HTTP para a API bancária.

O Expo Go não suporta o módulo NFC nativo `react-native-nfc-manager`; a interface pode exigir adaptação sem NFC para visualização. Para testar leitura/gravação NFC em Android, use um **development build** com o plugin de segurança da rede do projeto. A CA de usuário pode ser aceita nesse build de depuração (quando configurada), não em builds release genéricas; Expo Go não incorpora automaticamente a política de trust do projeto. Não afirme que Expo Go/NFC foram validados pelo HTTPS web.

## OAuth Google, limites e segurança

O portal usa URLs same-origin `/api/...`. Caso configure OAuth Google, o callback precisaria ser registrado no provedor, mas a CA privada local não é uma solução publicamente confiável e o provedor pode rejeitar/limitar o domínio. Quando as variáveis de cliente/segredo/callback não estão configuradas, `google_oauth_disabled` nos logs é **esperado**.

O TLS protege apenas cliente → tls-edge. Não há certificado público, disponibilidade externa, renovação por timer comprovada, mTLS, HSTS/CSP auditados, sistema bancário real nem homologação. Cabeçalhos básicos de segurança podem aparecer **duplicados** em respostas devido a configurações nos dois Nginx da borda; consolidação permanece pendente.

Não transfira a CA de laboratório para máquinas pessoais ou de terceiros, nunca divulgue chaves privadas/segredos, e use somente dados fictícios. Consulte [segurança](../seguranca/modelo-de-ameacas.md), [runbook](../operacao/manual-operacional.md) e [validação](../VALIDATION_MATRIX.md).
