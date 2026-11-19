# CJBank — implementação PQC experimental

Status: implementação opt-in, não homologada. Os algoritmos padronizados são fornecidos pela dependência cryptography 50.0.2 já fixada no Accounts API. Não se trata de banco real, certificação FIPS ou segurança absoluta.

## Iniciar e validar

Prepare o Docker, o .env e a CA pelo README principal. Na raiz do mesmo clone:

~~~bash
git pull --ff-only origin main
bash scripts/up-pqc.sh
~~~

O script cria uma seed ML-DSA aleatória uma única vez (ou preserva a existente), marca a assinatura como habilitada, inicia a stack padrão, executa selftest ML-KEM-768/ML-DSA-65, valida o Nginx alternativo em container temporário, aplica o overlay e força uma conexão TLS 1.3 com oferta exclusiva X25519MLKEM768 e validação de CA+hostname. Exige OpenSSL cliente e biblioteca do Nginx compatíveis (OpenSSL 3.5+); disponibilidade efetiva depende do build. Falha não é PASS. Não altera volumes do banco nem regenera JWT, MFA ou CA.

Para operar a stack PQC, adicione este último arquivo à função dc do README:
-f infra/docker-compose.pqc.yml. Para reativar após atualização, repita up-pqc.sh. O start padrão up-cjbank-local.sh volta ao Nginx base; a assinatura de recibos continua habilitada se o .env a mantiver. TLS 1.3 no overlay prefere grupo híbrido, com fallback clássico para compatibilidade. Não confunda com exigência PQC para todos os clientes. Certificado/CA continuam RSA. Não existe TLS PQC interno/mTLS nesta entrega.

## Comprovantes assinados pelo servidor

- GET /api/accounts/pqc/receipt-key (JWT): algoritmo, fingerprint SHA-256 (keyId), chave pública raw em base64.
- GET /api/accounts/transactions/{id}/signed-receipt (JWT): somente titulares autorizados pelo serviço get_receipt, que retorna 404 para terceiros.
- Resposta: algorithm, keyId, signedPayload (base64 dos bytes JSON), signature (base64 ML-DSA-65). O corpo assinado contém schema, algorithm, keyId, issuedAt UTC e o comprovante. Verificar bytes exatos com contexto CJBank receipt attestation v1; não assinar JSON reserializado. O envelope atesta a visão do servidor no momento da consulta, não a intenção do cliente nem um registro imutável no instante da transferência.
- O endpoint legado permanece inalterado; falha de assinatura não transforma uma transferência já concluída em falha. Quando desabilitado, endpoints PQC respondem 503.
- Não há chaves privadas nem tokens na resposta. Trate o comprovante como dado privado, inclusive no laboratório.
- Obtenha a chave pública através de canal confiável e confira a fingerprint separadamente; um envelope e uma chave recebidos juntos sem âncora de confiança não provam identidade. Preserve chaves públicas antigas para verificar recibos já exportados.

### Verificação independente

Com Python em ambiente de teste separado e a versão cryptography fixada no repositório, exporte a resposta do endpoint como receipt.json e a chave pública autenticada como trusted-key.json. Não coloque JWT ou senha no histórico de shell.

~~~bash
python3 -m venv .venv
.venv/bin/python -m pip install cryptography==50.0.2
PYTHONPATH=apps/backend/accounts-api .venv/bin/python -m accounts_api.pqc verify receipt.json trusted-key.json
PYTHONPATH=apps/backend/accounts-api .venv/bin/python -m accounts_api.pqc selftest
~~~

O verificador exige chave pública independente e rejeita alteração do payload, assinatura ou keyId. Nenhuma verificação necessita da seed privada.

## Custódia e operação

A seed de laboratório em infra/.env é compartilhada pelas réplicas do Accounts API e preservada em reinicialização. Nunca versionar/exibir o arquivo ou docker compose config expandido. Guarde backup criptografado e restrito do .env em armazenamento controlado. O Docker e administradores do host têm acesso a variáveis de ambiente; isto não equivale a KMS/HSM. Rotação/revogação formal e catálogo de chaves públicas históricas ainda precisam de implementação. Para desabilitar assinatura, edite PQC_RECEIPT_ENABLED=false preservando a seed e reinicie pelo start padrão. Se a seed de instalação ativa for perdida, restaure backup em vez de criar outra silenciosamente.

## Métricas e testes

No Prometheus: cjbank_pqc_receipt_enabled e cjbank_pqc_receipts_total{result="signed|error|disabled"} (resultados distintos, sem IDs, chaves ou dados bancários). Consulte sum(increase(cjbank_pqc_receipts_total[5m])) by (result) e cjbank_pqc_receipt_enabled no Grafana Explore. A coleta é pela rota /metrics interna existente. O Prometheus usa o alvo Accounts API declarado, não necessariamente uma série independente por réplica. O dashboard provisionado **CJ BANK — Segurança Pós-Quântica** tem 24 painéis (indicadores, estado por réplica, volume, desempenho HTTP, alertas, logs e contexto operacional), com UID cjbank-pqc-security. O alerta PQCReceiptSigningErrors detecta erros de assinatura registrados no período. O painel não mede handshake e não contém chaves. Validação real de negociação: bash scripts/test-pqc-tls.sh. Não inferir grupos negociados dos contadores de comprovantes.

A suíte pytest inclui roundtrip, assinatura alterada, payload alterado, chave errada, réplicas, configuração desabilitada e operação ML-KEM. A suíte de integração usa MariaDB descartável para verificar autenticação 401, autorização de origem/destino, isolamento de terceiros 404, verificação da assinatura, indisponibilidade 503 quando desabilitada e ausência de novo débito. CI e testes runtime devem ser conferidos antes de anunciar funcionamento; testes unitários não equivalem a validação E2E do banco.

## Limites e trabalho restante

| Camada | Estado |
|---|---|
| ML-DSA-65 | Código de assinatura e verificação de recibo autorizado, opt-in |
| ML-KEM-768 | Selftest real; grupo híbrido no overlay TLS, validação runtime necessária |
| TLS híbrido | Configuração opt-in, fallback clássico documentado |
| mTLS interno | Não implementado |
| Certificados PQC | Não implementados; CA e leaf RSA |
| E2EE entre titulares | Não implementado; exige chaves de clientes, identidade e recuperação |
| Criptografia de campos do ledger | Não implementada; preservar autorização/atomicidade |
| KMS/HSM, rotação, revogação | Não implementados; seed local é apenas laboratório |
| Assinatura no instante do commit e prova de consentimento do usuário | Não implementadas |
| Grafana/Zabbix | Métricas Prometheus, alerta e dashboard Grafana provisionado; validação runtime e coleta Zabbix específica pendentes |

Referências: https://csrc.nist.gov/pubs/fips/203/final ; https://csrc.nist.gov/pubs/fips/204/final ; https://cryptography.io/en/50.0.2/hazmat/primitives/asymmetric/mldsa/ ; https://docs.openssl.org/3.5/man3/SSL_CTX_set1_curves/ .
