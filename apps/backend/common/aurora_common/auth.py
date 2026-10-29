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
        user = tokens.verify_access_token(token)
    except InvalidTokenError as exc:
        raise AppError(401, "token invalido ou expirado") from exc
    if user.session_id:
        try:
            async with request.app.state.pool.connection() as conn:
                cur = await conn.execute(
                    "SELECT session_id FROM auth_sessions WHERE session_id=%s AND user_id=%s "
                    "AND customer_id=%s AND revoked_at IS NULL",
                    (user.session_id, user.user_id, user.customer_id),
                )
                if await cur.fetchone() is None:
                    raise AppError(401, "sessao revogada ou inexistente")
                await conn.execute(
                    "UPDATE auth_sessions SET last_seen_at=now() WHERE session_id=%s "
                    "AND last_seen_at < CURRENT_TIMESTAMP(6) - INTERVAL 1 MINUTE", (user.session_id,)
                )
        except AppError:
            raise
        except Exception as exc:
            raise AppError(503, "nao foi possivel validar a sessao") from exc
    return user


CurrentUser = Annotated[AuthenticatedUser, Depends(require_user)]
