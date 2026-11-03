# CJ Bank Mobile — Expo + NFC NDEF demonstrativo

> **Documentação técnica consolidada (03/11/2026):** [índice atualizado, diagramas Draw.io, operação, serviços, segurança e validação](../../docs/README.md). Este guia histórico/especializado permanece disponível e foi preservado.

Aplicativo React Native/Expo no projeto CJ-PROJECT. O servidor Metro/Expo roda em um container Node separado para mostrar o QR code; a API bancária continua no stack Docker existente.

## Funcionalidades implementadas

- Login e cadastro local usando o `auth-service`; JWT guardado em `expo-secure-store`.
- Saldo, conta, histórico/extrato e atualização manual.
- Emissão de cartão virtual demonstrativo, consulta, bloqueio e desbloqueio.
- Transferências e Pix simulados, com revisão do destinatário, confirmação e chave de idempotência.
- Quando o titular ativa MFA no perfil web, o app pede o código TOTP de seis dígitos antes de confirmar transferências, Pix, pagamentos de contas e pagamentos NFC; a repetição conserva a mesma chave de idempotência.
- Leitura e gravação de etiquetas NFC NDEF para pagamentos de teste. O pagamento só é enviado depois de uma confirmação explícita e usa um cartão demonstrativo ativo e o ledger fictício existente.
- Layout mobile alinhado ao banner oficial CJ BANK (azul-marinho, azul-ciano e branco), navegação inferior, acesso rápido, ocultação de saldo e estados de carregamento/erro.
- Gerenciamento de chaves Pix (criar/listar/excluir), pagamento de contas demonstrativo e consulta detalhada de movimentações.
- Extrato filtrável por transferências e pagamentos.

## MFA transacional

O aplicativo móvel não configura nem desativa MFA. Faça essa configuração no perfil da versão web. Com MFA habilitado, uma operação de transferência, Pix, pagamento de conta ou NFC pode solicitar um código TOTP atual (seis dígitos); informe o código na área de confirmação adicional do aplicativo. Um código inválido não envia uma nova operação, e os retries reutilizam a mesma chave de idempotência.

O segredo TOTP é criptografado no backend. Defina uma `MFA_ENCRYPTION_KEY` estável em `infra/.env` para evitar depender do segredo JWT para cifrar os segredos de autenticador. A chave Pix por telefone também precisa ser verificada pelo perfil web; o envio real de SMS exige `SMS_PROVIDER_URL` e `SMS_PROVIDER_TOKEN`. Sem provedor, não existe envio automático de SMS.

## Subir os containers e ver o QR code

1. Na raiz do repositório, copie `infra/.env.example` para `infra/.env`.
2. Descubra o IP local da máquina que executa o Docker (por exemplo, `hostname -I` no Linux). Edite `infra/.env` e defina **o IP LAN real**, não `localhost` nem o IP interno do container:

   ```dotenv
   API_BIND_ADDRESS=192.168.1.50
   EXPO_PUBLIC_API_URL=http://192.168.1.50:8080
   MOBILE_DEV_BIND_ADDRESS=127.0.0.1
   ```

   Substitua `192.168.1.50` pelo IP real da sua máquina. Se preferir um bind em todas as interfaces, use `API_BIND_ADDRESS=0.0.0.0`, mas restrinja o firewall do sistema operacional à sua rede privada. O backend permanece em HTTP para este laboratório; não o exponha à Internet.

3. Construa/inicie o backend normal e o container Expo:

   ```bash
   sudo docker compose --env-file infra/.env -f infra/docker-compose.yml config --quiet
   sudo docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --build
   sudo docker compose --profile mobile --env-file infra/.env -f infra/docker-compose.yml up -d --build mobile
   sudo docker compose --profile mobile --env-file infra/.env -f infra/docker-compose.yml logs -f mobile
   ```

4. O log do serviço `mobile` mostra o QR code do Expo. O telefone precisa alcançar o servidor Expo e a URL da API. Para a API, ambos devem estar na mesma LAN (ou use um endpoint HTTPS acessível ao dispositivo). Se mudar `EXPO_PUBLIC_API_URL`, recrie o serviço mobile porque essa variável é lida pelo Metro.

O container Expo está no perfil opcional `mobile` e não é iniciado pelo `docker compose up` normal. Sem `EXPO_TOKEN`, o container usa a rede LAN; telefone e computador precisam estar na mesma rede. Para acesso pelo telefone, configure `MOBILE_DEV_BIND_ADDRESS=0.0.0.0` e `API_BIND_ADDRESS=0.0.0.0` em `infra/.env` e restrinja o firewall do host à LAN. Para usar o túnel autenticado do Expo SDK 58, configure `EXPO_TOKEN` em `infra/.env`. O túnel transporta o bundle, mas **não cria túnel para a API bancária**.

## Testar no navegador do computador (Expo Web)

Com a stack do backend iniciada, rode este comando na raiz do repositório. Ele usa `127.0.0.1` para a API porque o JavaScript do navegador é executado no próprio computador, e desativa a abertura automática de navegador dentro do container:

```bash
sudo docker compose --profile mobile --env-file infra/.env -f infra/docker-compose.yml run --rm --no-deps --service-ports -e BROWSER=none -e EXPO_PUBLIC_API_URL=http://127.0.0.1:8080 mobile npm run start:web
```

Abra manualmente [http://127.0.0.1:8081](http://127.0.0.1:8081). O cAdvisor usa agora a porta host `18080`, evitando colisão com o Metro/Expo na `8081`.

No Web, a sessão usa `sessionStorage` do navegador e termina quando a aba/sessão é encerrada; isso é apenas para desenvolvimento. A versão nativa continua usando `expo-secure-store`. O adaptador Web desativa NFC explicitamente, pois leitura e gravação NFC requerem um development build nativo e hardware compatível. A API autoriza CORS somente para as duas origens locais usadas nesse tutorial.

## NFC: development build obrigatório

`react-native-nfc-manager` contém código nativo e não funciona no Expo Go padrão. Para usar leitura/gravação NFC, instale um development build próprio no telefone. Um caminho com EAS (requer conta Expo e internet):

```bash
cd apps/mobile
npx eas-cli build --profile development --platform android
```

Baixe e instale o APK gerado. Depois abra o development client e escaneie o QR do container Expo. Alternativamente, em uma máquina com Android SDK e dispositivo USB autorizado:

```bash
cd apps/mobile
npm ci
npx expo prebuild --platform android
npx expo run:android --device
npx expo start --dev-client --tunnel
```

Após adicionar ou alterar uma dependência nativa, reconstrua e reinstale o development build. Use um telefone Android com NFC e uma etiqueta NDEF gravável. Simuladores e aparelhos sem NFC não conseguem concluir a leitura.

## Formato da etiqueta NDEF

O botão **Gravar etiqueta NFC** codifica uma mensagem NDEF de texto contendo JSON neste formato:

```json
{
  "type": "CJ_BANK_PAY_V1",
  "destination": "BILLERS-0",
  "amountCents": 1250,
  "merchant": "Loja demonstrativa"
}
```

O fluxo aceita apenas o destino de lojista configurado e sempre pede confirmação do nome e valor antes do POST autenticado em `/api/accounts/cards/payments`. Etiquetas NFC comuns não são assinadas e podem ser copiadas ou alteradas; o app valida estrutura, destino e valor, mas a etiqueta não prova a identidade do lojista.

## Limites explícitos

Este projeto é um laboratório acadêmico de operações fictícias. O cartão representa um registro demonstrativo no banco, não um instrumento de pagamento emitido por bandeira/adquirente. NFC implementa leitura/gravação NDEF e inicia uma transferência para o ledger local de demonstração; **não implementa pagamento EMV/contactless, tokenização de carteira, secure element, PIN de rede, certificação PCI/EMV nem movimentação de dinheiro real**. Não aproxime cartões bancários reais e não use CPF, senha ou dados financeiros reais.

A tabela `payment_cards` faz parte do schema MariaDB em `db/mariadb/001_schema.sql` e é criada automaticamente quando um volume MariaDB novo é inicializado. Em um volume MariaDB já existente, faça backup e execute `bash scripts/migrate-db.sh` para reaplicar o schema idempotente antes de usar os endpoints de cartões. O script cria objetos ausentes, mas não altera automaticamente a definição de tabelas existentes nem importa dados de PostgreSQL.


## Testes rápidos da lógica mobile

Execute na raiz do repositório:

```bash
node --test apps/mobile/test/*.test.cjs
```

Os testes usam o runner nativo do Node.js, sem dependências extras, e cobrem conversão decimal para centavos sem erro de ponto flutuante, validação e compatibilidade das etiquetas NFC, além da reutilização de chaves de idempotência em tentativas repetidas. A mesma suíte roda na CI.
