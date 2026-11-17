# CJ-PROJECT — inventário criptográfico atual e proposta pós-quântica (PQC)

> **Histórico de arquitetura (16/11/2026):** inventário anterior à implementação experimental. Para o estado atualizado, comandos, testes e limites, consulte [PQC_IMPLEMENTACAO.md](../../seguranca/criptografia-pos-quantica.md). A implementação opt-in não comprova homologação, E2EE ou consentimento criptográfico do usuário. As descrições abaixo registram a situação anterior.

## 1. O que está realmente implementado no CJ-PROJECT

| Camada | Proteção atual | Arquivo/fonte | Limite comprovável pelo código |
| --- | --- | --- | --- |
| Navegador → TLS-edge | HTTPS TLS 1.2/1.3, certificado emitido por **CA privada local** | [`apps/tls-edge/nginx.conf`](../../../apps/tls-edge/nginx.conf), [`scripts/dev-ca.sh`](../../../scripts/dev-ca.sh) | Valida o transporte **até TLS-edge**, não cifra o conteúdo do ledger de ponta a ponta entre usuários |
| TLS-edge → firewall → gateway → serviços | HTTP em redes Docker internas | [Compose](../../../infra/docker-compose.yml), [HTTPS overlay](../../../infra/docker-compose.https.yml) | Não há mTLS entre os containers nessa topologia; hardening e segmentação são controles distintos |
| Login e sessão | Senhas com **bcrypt** (custo declarado `10`); tokens **JWT HS256** | [`passwords.py`](../../../apps/backend/auth-service/auth_service/passwords.py), [`security.py`](../../../apps/backend/common/aurora_common/security.py) | JWT é **assinado**, não cifrado; acesso autenticado não representa E2EE |
| MFA transacional | TOTP 6 dígitos / 30 s baseado em **HMAC-SHA1** conforme RFC 6238, janela ±1 e passo usado persistido | [`banking_extras.py`](../../../apps/backend/accounts-api/accounts_api/banking_extras.py) | SHA-1 no TOTP é componente do protocolo, **não** criptografia de mensagens/pagamentos |
| Segredo TOTP em repouso | **Fernet** (`cryptography`), chave derivada por SHA-256 da variável `MFA_ENCRYPTION_KEY` ou, como fallback, de `JWT_SECRET` | [`accounts_api/main.py`](../../../apps/backend/accounts-api/accounts_api/main.py), `account_security_settings` | Compose base não encaminha `MFA_ENCRYPTION_KEY` ao Accounts API; rotação de JWT pode quebrar leitura dos segredos MFA |
| OTP por telefone | HMAC-SHA256 do desafio e verificações de expiração/uso | [`banking_extras.py`](../../../apps/backend/accounts-api/accounts_api/banking_extras.py) | SMS depende de provedor externo; não substitui TLS nem proteção do dispositivo |
| Integridade bancária fictícia | SQL InnoDB, row locks `FOR UPDATE`, constraints e `Idempotency-Key` | [`services.py`](../../../apps/backend/accounts-api/accounts_api/services.py), [MariaDB](../../../db/mariadb/README.md) | **Integridade transacional**, distinta de assinatura criptográfica de cada comprovante |

**Nenhum arquivo inspecionado estabelece:** ML-KEM/ML-DSA executados, X25519MLKEM768 no TLS efetivo, certificados PQC, mensageria E2EE entre usuários, HSM/KMS dedicado ou chaves públicas de clientes provisionadas. Isso precisa de design, testes e infraestrutura específicos.

## 2. O que seria "criptografia pós-quântica nas transações entre usuários"?

Há três problemas diferentes; não trocar os nomes:

1. **Transporte híbrido resistente a ataque quântico**: TLS 1.3 pode combinar uma troca tradicional (ECDHE) com ML-KEM. Em 2026 a construção híbrida é descrita em **RFC 9954** e os grupos **X25519MLKEM768**, **SecP256r1MLKEM768** e **SecP384r1MLKEM1024** são definidos na **RFC 10024**. Isso protege o canal **onde configurado e negociado**; não torna o ledger "criptografado entre usuários".
2. **Autenticidade/assinatura de recibos**: ML-DSA (FIPS 204) pode, mediante especificação e gestão de chaves, assinar um registro ou recibo do **servidor**. Uma assinatura do servidor **não prova o consentimento criptográfico individual do cliente**.
3. **Sigilo ponta a ponta entre usuários**: somente possível para campos apropriados como uma **mensagem privada opcional**, quando cada destinatário gerencia ou recebe uma chave pública autenticada. **Valor, destinatário, saldo e estado da transação precisam permanecer processáveis pela Accounts API**; cifrar tudo no cliente quebraria a autorização, o ledger, os relatórios e a auditoria.

## 3. Algoritmos e padrões a considerar — sem codificar antes da decisão

| Padrão | Uso potencial | Status arquitetural no CJ-PROJECT |
| --- | --- | --- |
| **NIST FIPS 203 — ML-KEM-768** | Encapsulamento de segredo para transporte ou mensagens híbridas; ML-KEM sozinho **não cifra payload** | Proposto |
| **NIST FIPS 204 — ML-DSA** | Assinatura de recibos/artefatos autenticados com inventário de chaves | Proposto |
| **NIST FIPS 205 — SLH-DSA** | Alternativa de assinatura baseada em hashes para requisitos específicos | Referência, sem indicação de uso |
| **RFC 9954** (julho/2026) | Construção de troca híbrida TLS 1.3 | Referência |
| **RFC 10024** (agosto/2026) | Grupos híbridos TLS 1.3 X25519MLKEM768, SecP256r1MLKEM768 e SecP384r1MLKEM1024 | Candidato para PoC **somente se o build TLS local suportar** |

**Não implementar ML-KEM/ML-DSA "do zero", não criar primitivas caseiras e não ativar ciphers por nome sem verificar biblioteca TLS, negociação efetiva, compatibilidade de cliente e intermediação.** A imagem Nginx declarada não comprova suporte de seu OpenSSL para um grupo híbrido específico.

## 4. Modelo de ameaças e compatibilidade

| Ativo | Risco | Controles atuais | Adicional potencial |
| --- | --- | --- | --- |
| Credenciais em trânsito | Interceptação, endpoint falso | TLS + hostname/CA local, JWT/MFA | TLS híbrido **se suportado e negociado** |
| Dados internos no Docker | Acesso na bridge/host | Redes segmentadas, JWT, permissões | TLS/mTLS interno em cada hop; PQC híbrida é uma camada futura |
| Transferência simulada | Duplo débito, IDOR, concorrência | Identidade do titular, SQL/locks, idempotência | **Não é resolvido por PQC**; testes de integridade permanecem prioritários |
| Recibos | Alteração ou falsificação | Autorização, ledger, acesso à API | Assinatura de servidor ML-DSA, custódia de chaves |
| Mensagem privada entre titulares | Leitura por operadores do serviço | Não há campo E2EE declarado | Mensagens opcionais com esquema de chaves/autenticação/recuperação |
| Chaves e backups | Perda/roubo de segredos | `.env`, volumes locais, CA privada | Gestão de chaves/rotação, backup criptografado, políticas de acesso |

## 5. Proposta de implantação faseada — NÃO executar agora

**Fase 0: provar o funcionamento existente.** Confirmar login e sessão, ledger, idempotência, controle de concorrência, backup/restore isolado, observabilidade, CI e testes ponta a ponta. Documentos: [runbook de validação](../../runbooks/VALIDACAO_PONTA_A_PONTA.md) e [contratos transacionais](../../dados/integridade-transacional.md).

**Fase 1: PoC de TLS híbrido em uma stack isolada.** Inspecionar versões reais de Nginx/biblioteca TLS e navegador; usar implementações mantidas com suporte explícito ao padrão; medir negociação, certificados, compatibilidade de Firefox/Chrome, latência e falhas de fallback. Manter comportamento existente como referência, sem divulgar "PQC ativado" antes da prova do handshake.

**Fase 2: autenticidade de recibos e evidências.** Caso seja um objetivo acadêmico, especificar um formato canônico de recibo, versão de esquema, metadados, algoritmo/ID de chave, verificação independente, rotação e revogação. Testar que alterar valor/destinatário invalida a assinatura, que o servidor não pode forjar identidade do usuário e que backups preservam chaves de verificação.

**Fase 3: E2EE apenas de anotações opcionais entre usuários.** Definir enrolment/identidade pública, proteção contra substituição de chave, armazenamento, múltiplos dispositivos, recuperação de conta, perda de chave, rotação e metadados que continuam visíveis à API. **Nunca cifrar campos necessários para o motor do ledger**.

**Fase 4: governança e operação.** Runbooks de chaves, indicadores de uso/negociação, observabilidade sem vazamento de payload, plano de migração reversível, ameaças residuais, ensaios em ambiente segregado, documentação de desempenho e auditoria.

## 6. Critérios mínimos para afirmar "PQC validado"

- Biblioteca/versão concreta e algoritmo negociado comprovados por handshake/telemetria no ambiente de teste; não apenas tag Docker ou string no nginx.conf.
- Integração preserva HTTPS validado, autorização, MFA, JWT, idempotência, rollback e acessibilidade do frontend.
- Rejeita manipulação e repetição de payload, teste de compatibilidade entre browsers e falhas de negociação documentado.
- Chaves com origem confiável, ciclo de vida, backup/recuperação, rotação e privilégio mínimo descritos; testes de restauração passaram.
- Risco residual avaliado; não confundir "resistente a algoritmos quânticos conhecidos" com segurança absoluta.

## 7. Referências normativas oficiais

- [NIST FIPS 203 — ML-KEM](https://csrc.nist.gov/pubs/fips/203/final) (13/08/2024)
- [NIST FIPS 204 — ML-DSA](https://csrc.nist.gov/pubs/fips/204/final) (13/08/2024)
- [NIST FIPS 205 — SLH-DSA](https://csrc.nist.gov/pubs/fips/205/final) (13/08/2024)
- [RFC 9954 — Hybrid Key Exchange in TLS 1.3](https://www.rfc-editor.org/rfc/rfc9954.html) (07/2026)
- [RFC 10024 — PQ/T Hybrid Key Agreement Mechanisms for TLS 1.3](https://www.rfc-editor.org/rfc/rfc10024.html) (08/2026)

**Decisão histórica (16/11):** não alterar a criptografia da aplicação até concluir a validação de integridade e o desenho das chaves. A proposta acima é arquitetura e documentação, não funcionalidade entregue.
