# CJ-PROJECT: Autoridade Certificadora local e HTTPS de borda

## Visão geral

Navegador ou mobile com CA confiável -> HTTPS/8443 -> tls-edge Nginx -> firewall:8082 -> gateway -> frontend/auth/accounts/payments.

O TLS termina no serviço tls-edge; as chamadas entre containers seguem HTTP em redes privadas do Docker, não mTLS. Os serviços Grafana, Zabbix e Prometheus continuam isolados e não são publicados pelo endpoint HTTPS.

O overlay de Compose despublica as portas HTTP/8080 e 8090 do host e mantém a comunicação interna do load-generator. Exige Docker Compose 2.24 ou superior, que entende o operador YAML !override.

## Inicialização web local sem importação manual

Execute `bash scripts/up-https.sh` como usuário normal (não com `sudo`). Esse comando gera a CA/certificado se não existirem, chama `scripts/trust-dev-ca.sh` para instalar a confiança no sistema Debian e nos perfis Firefox/NSS existentes, inicia o Compose HTTPS e verifica as rotas do frontend e das APIs usando a confiança do próprio host. O script pode instalar `libnss3-tools` automaticamente. Depois de reiniciar o Firefox, acesse `https://localhost:8443` sem aceitar exceções de certificado.

Isso é exclusivo do **computador de desenvolvimento**: uma CA local não é automaticamente confiável em outros aparelhos. Para outros computadores ou acesso público sem configuração local de confiança, configure um domínio e um certificado de CA pública. Execute o script apenas em uma máquina de testes controlada: confiar em uma CA local concede a ela autoridade sobre sites HTTPS naquele host. A chave `infra/.local-ca/ca.key` nunca deve ser compartilhada.

## URL personalizada local: https://cjbank.com

Rode `bash scripts/up-cjbank-local.sh` como usuário normal. O comando faz tudo: aponta `cjbank.com` para `127.0.0.1` apenas no `/etc/hosts` local; configura porta HTTPS padrão 443 vinculada ao loopback; preserva segredos/volumes; reaproveita a CA do projeto e adiciona `DNS:cjbank.com` ao certificado do servidor; inicia a stack e verifica o frontend e APIs pela URL nova. Ele faz backup privado de `infra/.env` antes de alterar apenas quatro configurações. Reinicie o Firefox se já estava aberto.

Depois de configurado, use `https://cjbank.com` sem `:8443`. O comando `bash scripts/up-https.sh` também continua funcionando com as novas variáveis em `infra/.env`. Se precisar renovar o certificado, execute novamente o script específico do domínio.

**Atenção:** isto cria uma substituição local de um nome que poderia existir na Internet. O domínio público não é comprado ou controlado, usuários externos não verão este servidor e seu Debian deixará de acessar a versão pública desse nome enquanto a entrada de hosts existir. O certificado é de CA privada, não será automaticamente confiável fora do computador. Não use dados bancários reais neste laboratório.

## Preparação sem apagar volumes

Não sobrescreva infra/.env nem suas alterações locais de sub-redes Docker. Se o arquivo não existir, copie o exemplo.

Em infra/.env, ajuste:
  HTTPS_BIND_ADDRESS=127.0.0.1
  HTTPS_PORT=8443
  EXPO_PUBLIC_API_URL=https://127.0.0.1:8443
  GOOGLE_CALLBACK_URL=https://localhost:8443/api/auth/google/callback
  PORTAL_BASE_URL=https://localhost:8443

Para celular na LAN, altere EXPO_PUBLIC_API_URL para https://IP_LAN:8443; use HTTPS_BIND_ADDRESS=0.0.0.0 ou o IP LAN, limitando o acesso no firewall do SO à rede de teste.

A partir da raiz do repositório:
  bash scripts/dev-ca.sh IP_LAN_REAL
  bash scripts/up-https.sh
  bash scripts/test-https.sh localhost

A CA gera em infra/.local-ca: ca.crt (público), ca.key (PRIVADO), server.crt e server.key. O certificado de servidor possui SAN para localhost, 127.0.0.1 e o IPv4 LAN informado. Apenas server.crt e server.key são montados no tls-edge. A chave ca.key jamais deve sair do host. Assegure backup privado; perder a CA exigirá reinstalar confiança nos dispositivos de teste. Reexecute o script para renovar o certificado do servidor (60 dias) e recrie o tls-edge para carregá-lo.

Não use curl -k nem desative validação de certificado. Para testar sem instalar a CA no host, o script test-https.sh utiliza curl com --cacert.

## Confiar na CA em dispositivos de desenvolvimento

Android: copie somente infra/.local-ca/ca.crt para um APARELHO DE TESTE, instale como CA de usuário e compile um development build. O plugin Expo withCjNetworkSecurity impede HTTP e adiciona a CA de usuário como trust anchor SOMENTE quando android:debuggable=true. Builds release aceitam apenas as CAs de sistema. Para NFC, utilize npx expo run:android --device (após npm ci) ou EAS profile development. Expo Go não serve.

iOS: instale o certificado da CA como perfil e habilite confiança completa nas configurações de certificado. Não adicionamos exceções ATS inseguras. Não instale CA de laboratório em aparelho pessoal com contas reais.

Web: confie na CA explicitamente no perfil do navegador e visite https://localhost:8443. Para OAuth externo, cadastre callback HTTPS no provedor para o host/porta correspondentes. CAs privadas podem não ser aceitas por provedores públicos; utilize domínio e CA pública em produção.

## Limites de produção

Este desenho protege o tráfego cliente -> borda. Não acrescenta mTLS entre serviços, autenticação separada para o TLS edge, logs imutáveis, rotação automática de certificados ou uma PKI empresarial. Nenhum certificado/chave foi versionado. Nunca exponha o laboratório diretamente à Internet nem utilize documentos, senhas bancárias ou transações reais.

## Política de recursos e logs

O script de inicialização HTTPS também usa `infra/docker-compose.security.yml` como último overlay. Ele impõe rotação dos logs JSON (`10m × 3`), limites máximos de CPU/memória/PIDs, `no-new-privileges`, capacidades reduzidas nos serviços apropriados e filesystem read-only onde o runtime suporta volumes persistentes e `tmpfs`. Não substitui suas alterações locais no Compose principal; apenas complementa a configuração. Confirme os consumos de memória em um ambiente de desenvolvimento antes de usar esses limites em carga elevada. O TLS-edge recebe as mesmas garantias no próprio overlay HTTPS.

### Desenvolvimento Expo e política de transporte Android

O Android **release** proíbe HTTP (XML em `android/app/src/main/res/xml` criado pelo plugin) e aceita apenas autoridades do sistema. O Android **debug** utiliza uma versão sobreposta da configuração de rede em `android/app/src/debug/res/xml`, que permite HTTP **somente para a ferramenta de desenvolvimento Metro/Expo**, a qual precisa de comunicação local para o hot reload. Mesmo em debug, o arquivo `api-endpoint.js` **rejeita qualquer URL bancária HTTP** e mantém o tráfego de APIs obrigatoriamente em HTTPS. Em debug, a CA local de testes instalada pelo usuário pode ser confiável. Para uma build de produção, use um certificado emitido por uma CA pública; não adicione exceções HTTP ao app de release.
