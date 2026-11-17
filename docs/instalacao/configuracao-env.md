# Configuração do ambiente

[Índice da área](README.md) · [Documentação](../README.md)

A fonte de verdade é [infra/.env.example](../../infra/.env.example). Crie infra/.env apenas em instalação nova seguindo [instalação completa](instalacao-completa.md). Preservar nome Compose, senhas, JWT, chave MFA, seed PQC e CA; não regenerar em base persistente. Nunca publicar o .env ou saída expandida de docker compose config. Veja [catálogo de variáveis](../referencia/variaveis-de-ambiente.md) e [segredos](../seguranca/gerenciamento-de-segredos.md).
