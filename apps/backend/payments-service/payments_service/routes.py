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
    body = await service.create(
        request.headers.get("authorization"), command,
        idempotency_key=request.headers.get("idempotency-key"),
        transaction_totp=request.headers.get("x-transaction-totp"),
    )
    return JSONResponse(body, status_code=201)
