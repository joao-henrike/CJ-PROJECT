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

## Teste WAN local sem domínio próprio (Cloudflare Quick Tunnel)

**Decisão arquitetural:** o CJ BANK permanece hospedado integralmente no Kali Linux, com Docker, banco e observabilidade locais. A Cloudflare é apenas o intermediário de transporte público; não hospeda o backend nem persiste o banco. O tráfego passa pela rede Cloudflare e, portanto, **não** é uma conexão direta entre cliente e Kali.

Não é necessário registrar, comprar ou configurar domínio próprio. A função Quick Tunnel gera um endereço HTTPS temporário `https://<nome-aleatorio>.trycloudflare.com` e cessa quando o `cloudflared` é interrompido. É próprio para **testes**, sem disponibilidade garantida, com limite de 200 requisições simultâneas em andamento; o endereço muda ao reiniciar o túnel. Fonte: https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/ .

**Pré-requisitos:** use somente dados/contas fictícios e um ambiente de homologação isolado; rotacione qualquer segredo exposto; mantenha firewall, autenticação e limites habilitados. Não publique MariaDB, Grafana, Prometheus, Zabbix, Docker ou Metro. O Quick Tunnel da API **não** requer abertura de portas no roteador.

### 1. Origem local e Quick Tunnel

O instalador local configurou a resolução `cjbank.com -> 127.0.0.1` via `/etc/hosts`; esse nome é **apenas o hostname de origem local**, não o endereço público usado no app. O certificado foi assinado por `infra/.local-ca/ca.crt`, com SAN `cjbank.com`, e o TLS edge responde em `127.0.0.1:443`. O script a seguir verifica tudo isso **sem publicar segredos** e abre o túnel temporário mantendo validação do certificado de origem:

~~~bash
cd ~/Projects/CJ-PROJECT
bash scripts/start-cjbank-quick-tunnel.sh
~~~

O comando requer `cloudflared` instalado no **host Kali** e retorna um endereço `https://...trycloudflare.com` nos próprios logs. Mantém a conexão ativa no terminal. Referência de instalação: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/ .

Use `--origin-ca-pool` para confiar na CA local; não use `--no-tls-verify`. A URL de origem é `https://cjbank.com:443` (resolvida **localmente** pelo `/etc/hosts`), o que permite validação do hostname do certificado; a URL pública é diferente. Se `/etc/hosts`, porta ou CA não corresponderem ao ambiente, o script para com erro. Referência: https://developers.cloudflare.com/tunnel/troubleshooting/ .

### 2. Testar por uma rede externa

Em outro terminal, substitua pela **URL exata** gerada (não o exemplo):

~~~bash
bash scripts/test-cjbank-wan.sh https://SEU-ENDERECO.trycloudflare.com
~~~

Faça o mesmo teste no navegador do telefone com Wi-Fi desligado, acessando `https://SEU-ENDERECO.trycloudflare.com/api/auth/health`. Verifique também `401` para conta sem JWT e `404` para métricas privadas.

### 3. Iniciar Expo em modo túnel

O app nativo precisa da API HTTPS externa. A URL `EXPO_PUBLIC_API_URL` fica no bundle de desenvolvimento, por isso **troque a variável e reinicie o Expo** a cada novo Quick Tunnel:

~~~bash
cd ~/Projects/CJ-PROJECT/apps/mobile
npm ci
EXPO_PUBLIC_API_URL=https://SEU-ENDERECO.trycloudflare.com \
  npx expo start --dev-client --tunnel --port 8081
~~~

O Expo pode usar um serviço de retransmissão adicional **apenas para distribuir o bundle de desenvolvimento**, não para executar APIs ou armazenar dados bancários. NFC requer um development build com o módulo nativo. A API responde no endereço público HTTPS emitido pelo primeiro túnel, e o backend permanece no Kali. **Expo Web em outra origem** precisaria de CORS apropriado; priorize teste nativo (que não é restringido por CORS de navegador).

### 4. Escopo e limites

Teste em 4G/5G e outra rede Wi-Fi: inicialização, login, cadastro com código SMTP, sessão, saldo/extrato, Pix/transferências e pagamentos **fictícios**, cartões e NFC físico. Verifique logs, painéis e alertas internos **sem publicar a interface de monitoramento**. Pare os túneis com Ctrl+C ao concluir. O Quick Tunnel não atende estabilidade de produção, IP fixo, URL permanente nem tráfego de alta carga. O recurso `--allowed-mail` exige navegador interativo e **não é compatível com requisições não interativas `fetch` do app nativo**; não habilite essa barreira no túnel da API esperando que o app funcione. Fonte: https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/ .

O backend mobile exige `/api/auth/signup/start`, `/api/auth/signup/verify` e `/api/auth/signup/resend`; SMTP real permanece sujeito à configuração da conta remetente e políticas do provedor.
