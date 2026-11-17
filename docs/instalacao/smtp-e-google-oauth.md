# SMTP e Google OAuth

[Índice da área](README.md) · [Documentação](../README.md)

Cadastro com OTP depende de SMTP configurado; não há bypass de verificação quando o modo obrigatório está ativo. Consulte [procedimento SMTP](smtp-e-verificacao-email.md) e [Auth Service](../../apps/backend/auth-service/README.md). OAuth requer client ID, secret e callback coerente com a origem HTTPS e as credenciais autenticadas do provedor; sem configuração completa, login Google fica desabilitado. Nunca versionar credenciais.
