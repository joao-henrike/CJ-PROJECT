"""Endpoints HTTP do payments-service."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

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
    command = parse_payment_payload(await read_json_object(request))
    authorization = request.headers.get("authorization")
    # Preserve validation order: auth and payload errors win over a missing key.
    if not authorization or command is None:
        body = await service.create(authorization, command)
        return JSONResponse(body, status_code=201)
    idempotency_key = (request.headers.get("idempotency-key") or "").strip()
    if not idempotency_key or len(idempotency_key) > 100:
        from aurora_common.errors import AppError
        raise AppError(400, "Idempotency-Key obrigatoria (ate 100 caracteres)")
    body = await service.create(authorization, command, idempotency_key)
    return JSONResponse(body, status_code=201)
