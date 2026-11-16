"""Endpoints HTTP do auth-service. Só traduz HTTP <-> serviço; a regra fica em `services.py`."""

import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse

from aurora_common.auth import CurrentUser
from aurora_common.dbcheck import ping
from aurora_common.errors import error_message
from aurora_common.jsonlog import log_event
from aurora_common.web import client_ip, read_json_object

from auth_service import SERVICE_NAME
from auth_service.payloads import parse_login_payload, parse_signup_payload
from auth_service.services import AuthService

router = APIRouter()


def get_service(request: Request) -> AuthService:
    return request.app.state.service


Service = Annotated[AuthService, Depends(get_service)]


@router.get("/health")
async def health(request: Request, service: Service) -> JSONResponse:
    try:
        await ping(request.app.state.pool)
    except Exception as exc:
        # O detalhe (host, usuário, driver...) fica no log; o cliente recebe só o estado.
        log_event("health_check_failed", level="warn", error=error_message(exc))
        body = {"status": "unhealthy", "service": SERVICE_NAME, "error": "banco de dados indisponivel"}
        return JSONResponse(body, status_code=503)
    return JSONResponse({"status": "ok", "service": SERVICE_NAME, "googleOauth": service.google_enabled})


@router.post("/login")
async def login(request: Request, service: Service) -> JSONResponse:
    data = parse_login_payload(await read_json_object(request))
    result = await service.login(data, client_ip(request), request.headers.get("user-agent"))
    return JSONResponse({"token": result.token, "customer": {"id": result.customer_id, "fullName": result.full_name}})


@router.post("/signup")
async def signup(request: Request, service: Service) -> JSONResponse:
    if service.email_signup_required:
        return JSONResponse({"error": "cadastro requer verificacao por email; use /signup/start"}, status_code=409)
    result = await service.signup(parse_signup_payload(await read_json_object(request)),
        ip=client_ip(request), user_agent=request.headers.get("user-agent"))
    body = {
        "token": result.token,
        "customer": {"id": result.customer_id, "fullName": result.full_name},
        "account": {"accountNumber": result.account_number},
    }
    return JSONResponse(body, status_code=201)


@router.post("/signup/start")
async def signup_start(request: Request) -> JSONResponse:
    """Pede um código para o email; ainda não cria usuário, conta ou sessão."""
    data = parse_signup_payload(await read_json_object(request))
    result = await request.app.state.email_signups.start(data)
    return JSONResponse(result, status_code=202)


@router.post("/signup/resend")
async def signup_resend(request: Request) -> JSONResponse:
    body = await read_json_object(request)
    result = await request.app.state.email_signups.resend(body.get("challengeId"))
    return JSONResponse(result)


@router.post("/signup/verify")
async def signup_verify(request: Request) -> JSONResponse:
    body = await read_json_object(request)
    result = await request.app.state.email_signups.verify(
        body.get("challengeId"), body.get("code"),
        ip=client_ip(request), user_agent=request.headers.get("user-agent"),
    )
    return JSONResponse({
        "token": result.token,
        "customer": {"id": result.customer_id, "fullName": result.full_name},
        "account": {"accountNumber": result.account_number},
    }, status_code=201)


@router.put("/password")
async def change_password(request: Request, user: CurrentUser, service: Service) -> JSONResponse:
    body = await read_json_object(request)
    await service.change_password(
        username=user.username,
        current_password=body.get("currentPassword") if isinstance(body.get("currentPassword"), str) else None,
        new_password=body.get("newPassword") if isinstance(body.get("newPassword"), str) else None,
    )
    return JSONResponse({"status": "ok"})


@router.get("/google")
async def google_login(request: Request, service: Service) -> RedirectResponse:
    state = service.new_google_state()
    response = RedirectResponse(service.google_authorization_url(state), status_code=302)
    secure = request.headers.get("x-forwarded-proto", request.url.scheme).lower() == "https"
    response.set_cookie(
        "_oauth_state", state, max_age=300, httponly=True, secure=secure,
        samesite="lax", path="/api/auth/google/callback",
    )
    return response


@router.get("/google/callback")
async def google_callback(request: Request, service: Service) -> RedirectResponse:
    query = request.query_params
    state = query.get("state")
    saved_state = request.cookies.get("_oauth_state")
    if not state or not saved_state or not hmac.compare_digest(state.encode('utf-8'), saved_state.encode('utf-8')):
        state = None

    target = await service.google_callback(code=query.get("code"), state=state, error=query.get("error"),
        ip_address=client_ip(request), user_agent=request.headers.get("user-agent"))
    response = RedirectResponse(target, status_code=302)
    secure = request.headers.get("x-forwarded-proto", request.url.scheme).lower() == "https"
    response.delete_cookie(
        "_oauth_state", path="/api/auth/google/callback", httponly=True,
        secure=secure, samesite="lax",
    )
    return response
