# CI/CD rigoroso — Banco Aurora

A esteira deve tratar a aplicação como um gate verificável, não como um conjunto de avisos.

## Gates obrigatórios

| Camada | Critério |
|---|---|
| Política | estrutura, sintaxe Python/JS/Shell e Compose válidos |
| Python | Ruff, formatação e testes unitários |
| Integração | PostgreSQL efêmero e suíte integrada |
| Node | sintaxe e auditoria de dependências |
| Segurança | secrets, vulnerabilidades de dependências, Dockerfiles e manifests |
| Docker | build completo e scan de imagens |
| E2E | stack completa, health checks e smoke test |
| Resiliência | interrupção de uma réplica sem perda do serviço |
| Gate | qualquer falha obrigatória bloqueia publicação |
| Publicação | somente após o gate em main |
| Produção | Kubernetes protegido por environment/secrets e dry-run |

## Evidências

Cada job deve capturar stdout/stderr em artefatos. O relatório `ci-validation-errors.md` deve registrar a saída observada, o job que falhou e o critério técnico usado para interpretar o erro.

Correções não devem ser classificadas por opinião: devem ser justificadas pela saída da ferramenta, pelo contrato do projeto ou por uma regra técnica verificável.

## Deploy

O deploy efêmero Docker Compose é obrigatório para validar a aplicação. O deploy Kubernetes fica explicitamente protegido e só deve ser habilitado quando cluster, kubeconfig e secrets estiverem configurados.
