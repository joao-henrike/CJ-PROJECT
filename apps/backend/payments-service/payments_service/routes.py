"""Endpoints HTTP do payments-service."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from aurora_common.errors import AppError
from aurora_common.idempotency import IDEMPOTENCY_KEY_REQUIRED_MESSAGE, parse_idempotency_key
from aurora_common.web import read_json_object

from payments_service import SERVICE_NAME
from payments_service.payloads import parse_payment_payload
from payments_service.services import PaymentService

router = APIRouter()


def get_service(request: Request) -> PaymentService:
    return request.app.state.service


Service = Annotated[PaymentService, Depends(get_service)]


@router.get("/health")
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok", "service": SERVICE_NAME})


@router.post("/create")
async def create_payment(request: Request, service: Service) -> JSONResponse:
    authorization = request.headers.get("authorization")
    if not authorization:
        raise AppError(401, "token ausente")

    command = parse_payment_payload(await read_json_object(request))
    idempotency_key = parse_idempotency_key(request.headers.get("idempotency-key"))
    if idempotency_key is None:
        raise AppError(400, IDEMPOTENCY_KEY_REQUIRED_MESSAGE)

    body = await service.create(
        authorization,
        command,
        idempotency_key=idempotency_key,
    )
    return JSONResponse(body, status_code=201)
