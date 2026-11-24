# CJ Bank — Aplicativo Mobile, NFC e HTTPS

## Arquitetura de interfaces

A nova identidade visual preserva a marca CJ BANK do frontend web: azul-marinho, azul-ciano, branco e linguagem tipográfica da landing. O aplicativo Expo (React Native) foi reorganizado em módulos:
- App.js: estado e fluxos bancários;
- components.js: botões, formulários, cartões virtuais e itens de extrato;
- styles.js: componentes visuais com ajustes globais;
- design-system.js: paleta, tipografia, espaçamento e raios;
- api-endpoint.js: valida URL de API e exige HTTPS;
- formatting.js: valores em BRL;
- web-fonts.js: carrega Manrope na versão Expo Web.

Em plataformas móveis nativas, fontes do sistema são usadas como fallback. O app também oferece animações de opacidade que respeitam as preferências de acessibilidade.

## Funções preservadas

- Login, cadastro, sessão JWT no SecureStore, perfil e saldo do próprio titular;
- Extrato, consulta de comprovantes, Pix, chaves Pix, transferências e pagamentos fictícios;
- Emissão e bloqueio/desbloqueio de cartões virtuais;
- Pagamentos NFC: leitura/gravação de etiquetas NDEF, escolha de cartão virtual ativo, confirmação explícita, idempotência e MFA quando configurado. Endpoint: POST /api/accounts/cards/payments;
- A API continua conferindo identidade do titular; o aplicativo não usa a área de gerência para acessar outras contas.

NFC requer aparelho Android/iOS compatível e um development build contendo react-native-nfc-manager. Expo Go e Expo Web não podem executar o recurso nativo. Não existe EMV, cartão bancário real, carteira certificada nem dinheiro real.

## Relação com o domínio local da versão web

Em 14/11/2026, o frontend web foi validado com `https://cjbank.com` em **`127.0.0.1:443` no Debian**. Esse domínio **não é DNS público** e não resolve automaticamente para o servidor em um celular; não use `https://cjbank.com` como API mobile sem configuração específica de DNS, conectividade e confiança no dispositivo. O certificado local e a CA privada do Debian não devem ser distribuídos indiscriminadamente.

O aplicativo Expo Go/NFC **não foi validado** no ciclo de HTTPS de 14/11/2026. A abertura posterior pelo Expo Go Android via WAN foi confirmada em 24/11/2026 no procedimento ao final deste documento; NFC físico permanece não validado. Expo Go não inclui módulos nativos NFC; testes nativos precisam de *development build*. A visão completa da CA e modos de rede está em [guia HTTPS/CA](../../docs/MOBILE_HTTPS_CA.md), e a execução web confirmada está em [HTTPS local cjbank.com](../../docs/HTTPS_LOCAL_CJBANK.md).

## HTTPS obrigatório

Utilize o guia docs/MOBILE_HTTPS_CA.md. A origem do serviço bancário deve ser HTTPS:
EXPO_PUBLIC_API_URL=https://IP_DA_MAQUINA:8443

O valor é compilado no bundle do Expo. Se for alterado, refaça/reinicie a sessão de desenvolvimento. O aplicativo rejeita URLs HTTP por padrão. O servidor Expo Metro/8081 pode usar HTTP SOMENTE em desenvolvimento, enquanto o cliente da API sempre utiliza HTTPS.

## Testes

Na raiz do repositório:
    node --test apps/mobile/test/*.test.cjs
    node --check apps/mobile/api-endpoint.js
    node --check apps/mobile/plugins/withCjNetworkSecurity.js
    bash scripts/test-https.sh localhost

Esses testes verificam contratos e HTTPS. A leitura/gravação NFC real e o pagamento em dispositivo físico precisam de um teste end-to-end separado.

## Metro no desenvolvimento Android

O plugin de segurança produz uma configuração Android release que proíbe HTTP e uma sobreposição debug com HTTP disponível para Expo Metro/Hot Reload. **As APIs bancárias continuam HTTPS mesmo em debug**, impostas pelo validador de URL. NFC continua exigindo development build nativo em aparelho físico.

## Teste WAN sem domínio, conta Expo ou ferramentas instaladas no Kali

**Arquitetura:** o projeto continua integralmente no Docker local. Dois containers `cloudflared` criam **dois Quick Tunnels diferentes**:

- `cloudflared`: URL HTTPS pública da API e frontend, encaminha para `https://tls-edge:443` e valida o certificado emitido pela CA local.
- `cloudflared-metro`: URL HTTPS pública **somente do servidor Expo/Metro** (`http://mobile:8081` na rede Docker `default`).
- `mobile`: Expo SDK 58 em `--host lan` **dentro do container**, com `EXPO_PACKAGER_PROXY_URL` apontando para a URL pública de `cloudflared-metro`.

Isso **não exige `expo login`**, nem `@expo/ngrok`, nem serviço de Expo/Cloudflare instalado no host. A Cloudflare continua sendo um retransmissor externo de tráfego — não hospeda o banco.

### Passo 1 — API pública (mantido)

Com a stack HTTPS local iniciada:

~~~bash
cd ~/Projects/CJ-PROJECT
git pull --ff-only origin main
bash scripts/start-cjbank-quick-tunnel.sh
~~~

Copie a URL `https://...trycloudflare.com` exibida. Ctrl+C sai apenas dos logs e o túnel continua ativo.

### Passo 2 — Metro externo + aplicativo dentro do Compose

Em outro terminal, troque a URL pela gerada no passo 1:

~~~bash
cd ~/Projects/CJ-PROJECT
bash scripts/start-cjbank-mobile-wan.sh https://URL-DA-API.trycloudflare.com
~~~

O script cria automaticamente **a segunda URL `trycloudflare.com`**, configura `EXPO_PUBLIC_API_URL` para a primeira (API) e `EXPO_PACKAGER_PROXY_URL` para a segunda (Metro), e inicia o container `mobile` com `npm run start:lan` — sem usar o `--tunnel` do Expo. Ele imprime o link `exp+cj-bank-mobile://?__expo_url=...` para um **Development Build** já instalado no telefone, e também a URL HTTPS do Metro para colar manualmente no launcher.

Teste o celular em 4G/5G. Expo Go não contém o módulo NFC; a instalação de um Development Build do CJ BANK continua sendo um pré-requisito. A rota `/status` do Metro pode ser verificada pelo navegador na **segunda** URL. Não confunda as duas URLs: elas não são intercambiáveis.

### Passo 3 — Diagnóstico

~~~bash
bash scripts/test-cjbank-wan.sh https://URL-DA-API.trycloudflare.com
sudo docker compose --env-file infra/.env --profile https --profile wan --profile mobile --profile expo-wan \
  -f infra/docker-compose.yml -f infra/docker-compose.https.yml \
  -f infra/docker-compose.security.yml -f infra/docker-compose.pqc.yml \
  -f infra/docker-compose.wan.yml logs --tail=100 mobile cloudflared-metro
~~~

Se a conexão do Metro ainda falhar, verifique o endereço `/status` na segunda URL e os logs, porque o túnel pode estar ativo enquanto o servidor Metro inicia. Não habilite `noTLSVerify`, não publique portas privadas ou serviços de monitoramento.

### Encerrar os túneis

~~~bash
bash scripts/stop-cjbank-quick-tunnel.sh
~~~

Interrompe somente `cloudflared` e `cloudflared-metro`, preservando banco, serviços e volumes. O Expo pode continuar localmente, mas fica inacessível da WAN.

**Segurança:** as duas URLs Quick Tunnel são públicas e mudam ao reiniciar os containers. O Metro fornece bundle, código e ferramentas de desenvolvimento a quem tiver a URL: utilize exclusivamente dados fictícios, não exponha segredos e encerre ao terminar. Não usar para produção nem testes de carga agressivos. Não há garantia de disponibilidade do Quick Tunnel. Uma URL externa funcional não prova que um dispositivo possui o Development Build instalado ou que NFC físico funciona.

Referências: https://expo.dev/changelog/sdk-58 ; https://docs.expo.dev/more/expo-cli/ ; https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/ .

## Expo Go Android pela WAN — procedimento confirmado em 24/11/2026

**Evidência:** no commit `f9228fc9176d6066a9fdb02ce5098d41f1173c82`, o operador confirmou que o aplicativo abriu no Expo Go Android após executar o procedimento abaixo. A primeira tentativa com `--dev-client` e deep link `exp+cj-bank-mobile://` não abriu no Expo Go, embora o Metro respondesse `packager-status:running`. A correção usa `--go`, deep link `exps://` e a implementação stub de NFC já existente (`nfc-api.web.js`) montada somente no container de desenvolvimento.

Este resultado confirma a abertura do app pelo endereço WAN; não confirma ainda conexão exclusivamente por 4G/5G, todas as operações bancárias ou NFC físico. O modo Development Build acima continua sendo o modo nativo completo. O Expo Go instalado deve ser compatível com o SDK 58 do projeto.

### Inicializar API, Metro e QR Code

Pré-requisitos: stack HTTPS local saudável, certificados existentes, Docker Compose instalado, imagens acessíveis e Expo Go Android compatível. Execute na raiz do repositório, como usuário normal. O procedimento não instala pacotes no Kali, não altera arquivos versionados, não reinicia o backend e não abre portas no roteador. Ele recria os dois túneis e o container mobile, portanto os endereços anteriores deixam de valer.

~~~bash
cd ~/CJ-PROJECT

bash -e <<'BASH'
dc() {
    sudo docker compose \
        --env-file infra/.env \
        --profile https --profile wan --profile mobile --profile expo-wan \
        -f infra/docker-compose.yml \
        -f infra/docker-compose.https.yml \
        -f infra/docker-compose.security.yml \
        -f infra/docker-compose.pqc.yml \
        -f infra/docker-compose.wan.yml "$@"
}

get_url() {
    for i in $(seq 1 40); do
        url="$(dc logs --no-color "$1" 2>/dev/null |
            grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' |
            tail -n 1 || true)"
        if [ -n "$url" ]; then
            echo "$url"
            return 0
        fi
        sleep 2
    done
    return 1
}

dc up -d --no-deps --force-recreate cloudflared cloudflared-metro
API_URL="$(get_url cloudflared)"
METRO_URL="$(get_url cloudflared-metro)"
echo "API: $API_URL"
echo "METRO: $METRO_URL"

OVERRIDE="$(mktemp --suffix=.yml)"
trap 'rm -f "$OVERRIDE"' EXIT

cat > "$OVERRIDE" <<EOF
services:
  mobile:
    environment:
      EXPO_PUBLIC_API_URL: "$API_URL"
      EXPO_PACKAGER_PROXY_URL: "$METRO_URL"
    volumes:
      - "$PWD/apps/mobile/nfc-api.web.js:/app/nfc-api.js:ro"
    command: ["npx", "expo", "start", "--go", "--host", "lan", "--port", "8081", "--clear"]
EOF

dc -f "$OVERRIDE" up -d --no-deps --force-recreate mobile

EXPO_URL="exps://${METRO_URL#https://}"
echo "Expo Go: $EXPO_URL"

sudo docker run --rm python:3.12-slim sh -ec '
    pip install -q --no-cache-dir --root-user-action=ignore qrcode==8.2
    python -c "import qrcode,sys; q=qrcode.QRCode(border=4); q.add_data(sys.argv[1]); q.make(fit=True); q.print_ascii(invert=True)" "$1"
' sh "$EXPO_URL"

curl --retry 10 --retry-all-errors --retry-delay 3 --max-time 10 \
    -fsS "$METRO_URL/status"
echo
BASH
~~~

Abra Expo Go no Android e escaneie o QR Code. Esperado para o Metro: `packager-status:running`. O status sozinho não comprova o carregamento do aplicativo. Para acompanhar a execução:

~~~bash
sudo docker logs -f cj-project-mobile-1
~~~

Para confirmar WAN independente do Wi-Fi, teste em rede móvel com Wi-Fi desligado. Utilize somente contas e dados fictícios. Os dois Quick Tunnels são públicos e temporários; não publique dados pessoais, credenciais, endereços ativos de sessão ou ferramentas de monitoramento. Não desabilite a validação TLS. O stub de NFC não permite leitura/gravação física; nenhuma evidência de NFC deve ser atribuída a este teste.

Ao finalizar, encerre os túneis com `bash scripts/stop-cjbank-quick-tunnel.sh`. Para encerrar também o Metro, use `sudo docker stop cj-project-mobile-1`. Para retornar ao Development Build com NFC original, use o fluxo WAN anterior, que recria o mobile sem o override temporário; é necessário ter o build nativo compatível instalado.

### Limites e manutenção

O comando foi confirmado manualmente pelo operador, não por CI nem por teste automatizado de dispositivo. A criação de um script dedicado e versionado de inicialização Expo Go continua como melhoria futura; nesta atualização somente a documentação é alterada. O QR Code deve ser regenerado a cada novo túnel, e a API deve permanecer HTTPS.
