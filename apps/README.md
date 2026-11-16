# Apps — mapa de componentes executáveis do CJ-PROJECT

> Consulte primeiro [infraestrutura Compose](../infra/README.md), [docs principais](../docs/README.md), [versões](../docs/VERSOES_DEPENDENCIAS_MAIN.md). **A `main` contém aplicação de laboratório com operações bancárias fictícias.**

| Componente | Página própria | Papel no runtime |
| --- | --- | --- |
| Frontend web | [frontend/README.md](frontend/README.md) · [Páginas e contratos](frontend/PAGINAS_E_CONTRATOS.md) | Express 3000 + HTML/CSS/JS, conteúdo estático e métricas |
| Auth Service | [backend/auth-service/README.md](backend/auth-service/README.md) | Cadastro, login e OAuth opcional |
| Accounts API | [backend/accounts-api/README.md](backend/accounts-api/README.md) | Conta, ledger, Pix/cartões, MFA, RBAC, agendamento |
| Payments Service | [backend/payments-service/README.md](backend/payments-service/README.md) | Fachada HTTP de pagamentos simulados |
| Biblioteca backend comum | [backend/common/README.md](backend/common/README.md) | Segurança, conexão DB, telemetria e testes |
| Backend (documentação transversal) | [backend/README.md](backend/README.md) | Arquitetura Python e testes da suíte |
| Gateway | [gateway/README.md](gateway/README.md) | Nginx roteamento dinâmico DNS Docker |
| Firewall HTTP | [firewall/README.md](firewall/README.md) | Controle de métodos, headers, limites e rate limiting |
| TLS-edge | [tls-edge/README.md](tls-edge/README.md) | Terminação TLS local porta 443 |
| Mobile | [mobile/README.md](mobile/README.md) | Expo/React Native, HTTPS e NFC demonstrativo |
| Autoscaler | [autoscaler/README.md](autoscaler/README.md) | Profile opcional com Docker socket privilegiado |
| Load Generator | [load-generator/README.md](load-generator/README.md) | Tráfego sintético que escreve no ledger fictício |
| Portal legado | [portal/README.md](portal/README.md) | Histórico, não executado na stack principal |

## Fluxo

```text
Browser → TLS-edge:443 → firewall:8082 → gateway:80
  → frontend:3000 (HTML/JS)
  → auth-service:3000 → MariaDB
  → accounts-api:3000 → MariaDB
  → payments-service:3000 → accounts-api
```

Os serviços internos são resolvidos por DNS Docker e possuem redes segmentadas, variáveis, healthchecks e dois replicas declaradas no backend/frontend. Para comandos de operação use [runbooks](../docs/runbooks/README.md); para sintomas de erro use [playbooks](../docs/playbooks/README.md). Perfis opcionais não estão necessariamente habilitados.
