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

## Acesso WAN — cloudflared 100% em Docker Compose (sem domínio próprio)

**Todos os processos da aplicação**, incluindo o cliente `cloudflared` e o Expo/Metro, rodam em containers do CJ-PROJECT. O script no Kali apenas executa `docker compose`; não é necessário instalar `cloudflared` ou Expo no sistema operacional. Nenhum serviço de banco, observabilidade ou API é hospedado na Cloudflare. A Cloudflare continua sendo a **rede de retransmissão** e termina o HTTPS público; o tráfego passa por ela.

O overlay opt-in `infra/docker-compose.wan.yml` adiciona `cloudflared` ao `edge_net` e aponta exclusivamente para `https://tls-edge:443`. O CA local `infra/.local-ca/ca.crt` é montado read-only no túnel e o parâmetro `--origin-server-name=cjbank.com` preserva a verificação criptográfica da origem. Não altere para `--no-tls-verify`. Nenhuma porta do cloudflared é publicada no host. **Não é necessário domínio próprio, IP público nem port forwarding.** Quick Tunnels geram endereços `trycloudflare.com` temporários.

**Antes de usar a WAN**: execute somente em laboratório isolado com dados fictícios. Rotacione segredos expostos, não reutilize dados reais, mantenha JWT, firewall, limitação por IP e rede interna. Qualquer pessoa com o endereço público pode tentar acessar os endpoints expostos; não considere o Quick Tunnel uma autorização. Os containers MariaDB, Grafana, Zabbix, Docker e Prometheus não podem ser publicados.

### A. Subir o túnel do próprio projeto

Com a stack HTTPS do CJ BANK já saudável:

~~~bash
cd ~/Projects/CJ-PROJECT
git pull --ff-only origin main
bash scripts/start-cjbank-quick-tunnel.sh
~~~

O Docker Compose baixa a imagem oficial `cloudflare/cloudflared` para rodar o container `cloudflared`; nenhum executável é instalado no Kali. O script verifica o certificado antes de subir o serviço e acompanha os logs. Copie a URL `https://...trycloudflare.com`. **Ctrl+C encerra apenas a visualização dos logs.**

### B. Validar pela WAN

~~~bash
bash scripts/test-cjbank-wan.sh https://SUA-URL.trycloudflare.com
~~~

No telefone com Wi-Fi desligado, acesse `https://SUA-URL.trycloudflare.com/api/auth/health`. A checagem de `401` em uma rota privada e `404` em métricas não substitui teste completo de segurança.

### C. Subir o Expo no próprio projeto

~~~bash
bash scripts/start-cjbank-mobile-wan.sh https://SUA-URL.trycloudflare.com
~~~

O script injeta `EXPO_PUBLIC_API_URL` no serviço `mobile` do Compose e inicia o Metro no modo túnel do Expo. O QR e os logs aparecerão no terminal. O Expo Tunnel é independente do Quick Tunnel usado pela **API**; ambos são intermediários externos apenas de transporte. NFC requer um development build instalado no telefone, pois Expo Go não inclui o módulo. A URL da API faz parte do bundle de desenvolvimento, não pode ser segredo. O Expo Web tem restrições de CORS; priorize o app nativo para esta homologação.

### D. Parar o acesso externo

~~~bash
bash scripts/stop-cjbank-quick-tunnel.sh
~~~

O comando interrompe apenas o `cloudflared`, preservando backend, HTTPS local, banco e monitoramento. Para parar também o Expo, use `docker compose ... stop mobile` com os mesmos arquivos do overlay WAN. Não use `down -v`.

### Restrições do Quick Tunnel

Uso experimental, sem garantia de disponibilidade, até 200 requisições em andamento por túnel, e endereço regenerado quando o processo reinicia. Um novo endereço requer recriar `mobile` usando o novo URL; nenhum app já empacotado recebe a troca automaticamente. Não desabilite proteções para testes de carga públicos.

Referências: https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/ e https://developers.cloudflare.com/tunnel/troubleshooting/ .
