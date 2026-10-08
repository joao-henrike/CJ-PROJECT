"""Endpoints HTTP do accounts-api. Só traduz HTTP <-> serviço; a regra fica em `services.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from aurora_common.dbcheck import ping
from aurora_common.errors import AppError, error_message
from aurora_common.idempotency import IDEMPOTENCY_KEY_REQUIRED_MESSAGE, parse_idempotency_key
from aurora_common.jsonlog import log_event
from aurora_common.auth import CurrentUser, require_user
from aurora_common.web import read_json_object

from accounts_api import SERVICE_NAME
from accounts_api.params import parse_kind, parse_limit, parse_offset, parse_transaction_id
from accounts_api.payloads import parse_transfer_payload
from accounts_api.presenters import (
    balance_json,
    lookup_json,
    profile_json,
    receipt_json,
    statement_json,
    transfer_json,
)
from accounts_api.services import AccountsService

router = APIRouter()


def get_service(request: Request) -> AccountsService:
    return request.app.state.service


Service = Annotated[AccountsService, Depends(get_service)]


@router.get("/health")
async def health(request: Request) -> JSONResponse:
    try:
        await ping(request.app.state.pool)
    except Exception as exc:
        # O detalhe (host, usuário, driver...) fica no log; o cliente recebe só o estado.
        log_event("health_check_failed", level="warn", error=error_message(exc))
        body = {"status": "unhealthy", "service": SERVICE_NAME, "error": "banco de dados indisponivel"}
        return JSONResponse(body, status_code=503)
    return JSONResponse({"status": "ok", "service": SERVICE_NAME})


# A conta consultada é sempre a do próprio titular do JWT (evita IDOR).
@router.get("/balance/me")
async def balance_me(user: CurrentUser, service: Service) -> JSONResponse:
    return JSONResponse(balance_json(await service.get_balance(user.customer_id)))


@router.get("/me")
async def me(user: CurrentUser, service: Service) -> JSONResponse:
    return JSONResponse(profile_json(await service.get_profile(user.customer_id)))


@router.get("/transactions")
async def list_transactions(request: Request, user: CurrentUser, service: Service) -> JSONResponse:
    query = request.query_params
    statement = await service.get_statement(
        user.customer_id,
        limit=parse_limit(query.get("limit")),
        offset=parse_offset(query.get("offset")),
        kind=parse_kind(query.get("kind")),
    )
    return JSONResponse(statement_json(statement))


# Número de conta OU chave Pix (cpf/e-mail/aleatória) no mesmo parâmetro.
@router.get("/lookup/{identifier}", dependencies=[Depends(require_user)])
async def lookup(request: Request, service: Service) -> JSONResponse:
    return JSONResponse(lookup_json(await service.lookup(request.path_params["identifier"])))


# O parâmetro se chama `id` (e não `transaction_id`) para o label `rota`
# continuar sendo `/transactions/:id`, como no Node.
@router.get("/transactions/{id}")
async def transaction_detail(request: Request, user: CurrentUser, service: Service) -> JSONResponse:
    transaction_id = parse_transaction_id(request.path_params["id"])
    if transaction_id is None:
        raise AppError(400, "identificador invalido")
    return JSONResponse(receipt_json(await service.get_receipt(user.customer_id, transaction_id)))


@router.post("/transfers")
async def create_transfer(request: Request, user: CurrentUser, service: Service) -> JSONResponse:
    command = parse_transfer_payload(await read_json_object(request))
    if command is None:
        raise service.reject_invalid_payload(user.customer_id)

    idempotency_key = parse_idempotency_key(request.headers.get("idempotency-key"))
    if idempotency_key is None:
        raise AppError(400, IDEMPOTENCY_KEY_REQUIRED_MESSAGE)

    scope = request.headers.get("x-aurora-idempotency-scope") or "transfer"
    context = request.headers.get("x-aurora-idempotency-context") or ""
    receipt = await service.transfer(
        user.customer_id,
        command,
        idempotency_key=idempotency_key,
        idempotency_scope=scope,
        idempotency_context=context,
    )
    return JSONResponse(transfer_json(receipt), status_code=201)
