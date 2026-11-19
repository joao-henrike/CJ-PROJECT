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

## Teste WAN controlado (Expo + HTTPS público)

O app exige uma URL HTTPS alcançável pelo telefone, independente do túnel do Expo. Não use `cjbank.com` do `/etc/hosts` como domínio público; use um subdomínio sob seu controle, por exemplo `api-staging.SEUDOMINIO` (exemplo, não configure literalmente). Não coloque senhas, tokens ou segredos em `EXPO_PUBLIC_*`: estas variáveis são públicas no bundle.

**Pré-requisitos de segurança:** ambiente de homologação com banco de dados isolado e dados fictícios, segredos diferentes dos locais e rotação dos segredos anteriormente expostos; autenticação e limites por IP ativos. Não publique Docker, MariaDB, Grafana, Prometheus, Zabbix, Expo Metro ou interfaces administrativas diretamente no roteador. Não desative verificação TLS para conseguir conectar.

1. Provisionar Cloudflare Tunnel sob um domínio próprio e publicar somente a borda `tls-edge` usando um hostname de staging. Manter a porta de origem em loopback e, com CA privada, configurar `originServerName` igual ao nome do certificado local (`cjbank.com`) e `caPool` apontando para a CA local; nunca usar `noTLSVerify`. Referência: https://developers.cloudflare.com/tunnel/troubleshooting/https-origins/ . Um túnel acessível pela internet exige autenticação/limitação na aplicação; Cloudflare Access com login de navegador não é automaticamente compatível com `fetch` nativo do app.
2. Rodar `bash scripts/test-cjbank-wan.sh https://api-staging.SEUDOMINIO` a partir de outra rede para verificar HTTPS, saúde das APIs, autenticação obrigatória e bloqueio de métricas. Confirmar a origem pelo celular em 4G/5G (Wi-Fi desligado): `https://api-staging.SEUDOMINIO/api/auth/health`. Verificar `401` em `/api/accounts/me` sem JWT e `404` em `/metrics`. `200` nos health checks comprova conectividade, não segurança completa.
3. No Kali, em `apps/mobile`, executar `npm ci` e `EXPO_PUBLIC_API_URL=https://api-staging.SEUDOMINIO npx expo start --dev-client --tunnel --port 8081`. Instalar um **development build** do CJ BANK no dispositivo (Expo Go não tem o módulo nativo NFC) e escanear o QR. O túnel do Expo expõe apenas o bundle de desenvolvimento, e não a API.
4. Testar login e logout, cadastro com código por e-mail, saldo/extrato, Pix e transferências fictícias, pagamentos e cartões virtuais; NFC precisa de aparelho e etiqueta NDEF compatíveis. Testar em 4G/5G, outra rede Wi-Fi e em redes diferentes; registrar status, latência e erros sem capturar JWT/OTP.
5. Ao terminar, desabilitar a rota pública de staging (ou restringir acesso) e interromper o Expo Tunnel. Não executar testes de carga agressivos pela internet pública nem desativar os rate limits do firewall.

O backend expõe cadastro com `/api/auth/signup/start`, `/api/auth/signup/verify` e `/api/auth/signup/resend`, e a tela mobile foi atualizada para esse fluxo. O envio real SMTP depende de uma conta autorizada e funcional no ambiente de staging.
