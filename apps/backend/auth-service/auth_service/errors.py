"""Exceções de domínio levantadas pela camada de persistência/segurança (sem HTTP)."""


class DuplicateUsernameError(Exception):
    """Já existe usuário com esse username (violação de unicidade no banco)."""


class DuplicateDocumentError(Exception):
    """Já existe cliente com esse documento (violação de unicidade no banco)."""


class InvalidPasswordError(ValueError):
    """Senha que o algoritmo de hash não consegue processar (ex.: byte nulo)."""


class DuplicateEmailError(Exception):
    """Endereco de email ja pertence a outra conta."""
