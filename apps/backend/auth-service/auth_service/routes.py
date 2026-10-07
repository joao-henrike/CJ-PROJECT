"""Endpoints HTTP do auth-service. Só traduz HTTP <-> serviço; a regra fica em `services.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse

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
    result = await service.login(data, client_ip(request))
    return JSONResponse({"token": result.token, "customer": {"id": result.customer_id, "fullName": result.full_name}})


@router.post("/signup")
async def signup(request: Request, service: Service) -> JSONResponse:
    result = await service.signup(parse_signup_payload(await read_json_object(request)))
    body = {
        "token": result.token,
        "customer": {"id": result.customer_id, "fullName": result.full_name},
        "account": {"accountNumber": result.account_number},
    }
    return JSONResponse(body, status_code=201)


@router.get("/google")
async def google_login(service: Service) -> RedirectResponse:
    return RedirectResponse(service.google_authorization_url(), status_code=302)


@router.get("/google/callback")
async def google_callback(request: Request, service: Service) -> RedirectResponse:
    query = request.query_params
    target = await service.google_callback(
        code=query.get("code"), state=query.get("state"), error=query.get("error")
    )
    return RedirectResponse(target, status_code=302)
