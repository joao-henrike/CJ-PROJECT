"""Autenticação por JWT como dependência do FastAPI.

Fica fora de `web.py` de propósito: só quem PROTEGE rotas (accounts-api) importa este
módulo — e, com ele, o PyJWT. O payments-service importa `web.py` e não declara PyJWT.
"""

from typing import Annotated

from fastapi import Depends, Request

from aurora_common.errors import AppError
from aurora_common.security import AuthenticatedUser, InvalidTokenError, TokenService, parse_bearer_token


async def require_user(request: Request) -> AuthenticatedUser:
    """Autentica a requisição pelo JWT do cabeçalho `Authorization`.

    Usa o `TokenService` guardado em `app.state.tokens`. As mensagens de erro
    são as mesmas do Node: o frontend desloga o usuário em qualquer 401.
    """
    token = parse_bearer_token(request.headers.get("authorization"))
    if not token:
        raise AppError(401, "token ausente")
    tokens: TokenService = request.app.state.tokens
    try:
        return tokens.verify_access_token(token)
    except InvalidTokenError as exc:
        raise AppError(401, "token invalido ou expirado") from exc


CurrentUser = Annotated[AuthenticatedUser, Depends(require_user)]
