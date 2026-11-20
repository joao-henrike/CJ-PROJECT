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

O aplicativo Expo Go/NFC **não foi validado** neste ciclo de HTTPS. Expo Go não inclui módulos nativos NFC; testes nativos precisam de *development build*. A visão completa da CA e modos de rede está em [guia HTTPS/CA](../../docs/MOBILE_HTTPS_CA.md), e a execução web confirmada está em [HTTPS local cjbank.com](../../docs/HTTPS_LOCAL_CJBANK.md).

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
