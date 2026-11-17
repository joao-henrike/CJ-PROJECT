"""Endpoints HTTP do accounts-api. Só traduz HTTP <-> serviço; a regra fica em `services.py`."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from aurora_common.dbcheck import ping
from aurora_common.errors import AppError, error_message
from aurora_common.jsonlog import log_event
from aurora_common.auth import CurrentUser, require_user
from aurora_common.web import read_json_object

from accounts_api import SERVICE_NAME
from accounts_api.cards import CardsService
from accounts_api.banking_extras import require_transaction_mfa, router as banking_extras_router
from accounts_api.params import parse_kind, parse_limit, parse_offset, parse_transaction_id
from accounts_api.payloads import parse_transfer_payload
from accounts_api.pix import PixService
from accounts_api.presenters import (
    balance_json,
    lookup_json,
    profile_json,
    receipt_json,
    statement_json,
    transfer_json,
    pix_key_json,
    payment_card_json,
)
from accounts_api.services import AccountsService

router = APIRouter()


def get_service(request: Request) -> AccountsService:
    return request.app.state.service


Service = Annotated[AccountsService, Depends(get_service)]


def get_pix_service(request: Request) -> PixService:
    return request.app.state.pix_service


Pix = Annotated[PixService, Depends(get_pix_service)]


def get_cards_service(request: Request) -> CardsService:
    return request.app.state.cards_service


Cards = Annotated[CardsService, Depends(get_cards_service)]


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


@router.get("/pqc/receipt-key")
async def receipt_public_key(request: Request, user: CurrentUser) -> JSONResponse:
    signer = getattr(request.app.state, "receipt_signer", None)
    if signer is None:
        raise AppError(503, "assinatura PQC nao habilitada")
    return JSONResponse(signer.public_record(), headers={"Cache-Control": "no-store"})


@router.get("/transactions/{id}/signed-receipt")
async def signed_transaction_receipt(request: Request, user: CurrentUser, service: Service) -> JSONResponse:
    transaction_id = parse_transaction_id(request.path_params["id"])
    if transaction_id is None:
        raise AppError(400, "identificador invalido")
    # Reuse the existing holder/recipient authorization; no signing arbitrary payloads.
    receipt = receipt_json(await service.get_receipt(user.customer_id, transaction_id))
    signer = getattr(request.app.state, "receipt_signer", None)
    events = request.app.state.pqc_events
    if signer is None:
        events.labels("disabled").inc()
        raise AppError(503, "assinatura PQC nao habilitada")
    try:
        envelope = await run_in_threadpool(signer.attest, receipt)
    except Exception as exc:
        events.labels("error").inc()
        log_event("pqc_receipt_error", level="error")
        raise AppError(503, "assinatura PQC indisponivel") from exc
    events.labels("signed").inc()
    return JSONResponse(envelope, headers={"Cache-Control": "no-store"})


@router.post("/transfers")
async def create_transfer(request: Request, user: CurrentUser, service: Service) -> JSONResponse:
    await require_transaction_mfa(request, user)
    command = parse_transfer_payload(
        await read_json_object(request), idempotency_key=request.headers.get("idempotency-key")
    )
    if command is None:
        raise service.reject_invalid_payload(user.customer_id)
    receipt = await service.transfer(user.customer_id, command)
    return JSONResponse(transfer_json(receipt), status_code=201)


# API Pix: todas as operações usam a conta derivada do JWT.
@router.get("/pix/keys")
async def list_pix_keys(user: CurrentUser, pix: Pix) -> JSONResponse:
    keys = await pix.list_keys(user.customer_id)
    return JSONResponse({"items": [pix_key_json(key) for key in keys]})


@router.post("/pix/keys")
async def create_pix_key(request: Request, user: CurrentUser, pix: Pix) -> JSONResponse:
    body = await read_json_object(request)
    key_type = body.get("keyType")
    if not isinstance(key_type, str):
        raise AppError(400, "keyType deve ser cpf, email, random ou phone")
    key, created = await pix.create_key(user.customer_id, key_type)
    return JSONResponse(pix_key_json(key), status_code=201 if created else 200)


@router.delete("/pix/keys/{key_id}")
async def delete_pix_key(request: Request, user: CurrentUser, pix: Pix) -> Response:
    raw_id = request.path_params["key_id"]
    if not raw_id.isascii() or not raw_id.isdigit() or int(raw_id) < 1:
        raise AppError(400, "identificador invalido")
    await pix.delete_key(user.customer_id, int(raw_id))
    return Response(status_code=204)


@router.post("/pix/transfers")
async def pix_transfer(request: Request, user: CurrentUser, pix: Pix) -> JSONResponse:
    await require_transaction_mfa(request, user)
    body = await read_json_object(request)
    command = parse_transfer_payload(
        {"destIdentifier": body.get("pixKey"), "amountCents": body.get("amountCents")},
        idempotency_key=request.headers.get("idempotency-key"),
    )
    if command is None:
        raise AppError(400, "pixKey e amountCents (inteiro positivo, em centavos) sao obrigatorios")
    receipt = await pix.transfer(user.customer_id, command)
    return JSONResponse(transfer_json(receipt), status_code=201)


# Cartões virtuais demonstrativos. O backend não gera PAN/CVV nem tokeniza cartão EMV.
@router.get("/cards")
async def list_cards(user: CurrentUser, cards: Cards) -> JSONResponse:
    items = await cards.list_cards(user.customer_id)
    return JSONResponse({"items": [payment_card_json(card) for card in items]})


@router.post("/cards")
async def create_card(request: Request, user: CurrentUser, cards: Cards) -> JSONResponse:
    body = await read_json_object(request)
    card_type = body.get("type", "virtual")
    if not isinstance(card_type, str):
        raise AppError(400, "type deve ser virtual")
    card = await cards.create_card(user.customer_id, card_type)
    return JSONResponse(payment_card_json(card), status_code=201)


@router.post("/cards/{card_id}/status")
async def update_card_status(request: Request, user: CurrentUser, cards: Cards) -> JSONResponse:
    raw_id = request.path_params["card_id"]
    if not raw_id.isascii() or not raw_id.isdigit() or int(raw_id) < 1:
        raise AppError(400, "identificador de cartao invalido")
    body = await read_json_object(request)
    status = body.get("status")
    if not isinstance(status, str):
        raise AppError(400, "status deve ser active ou frozen")
    card = await cards.set_status(user.customer_id, int(raw_id), status)
    return JSONResponse(payment_card_json(card))


@router.post("/cards/payments")
async def create_nfc_card_payment(request: Request, user: CurrentUser, service: Service, cards: Cards) -> JSONResponse:
    await require_transaction_mfa(request, user)
    """Confirma pagamento NDEF demonstrativo usando um cartão ativo e o ledger fictício."""
    body = await read_json_object(request)
    card_id = body.get("cardId")
    if isinstance(card_id, bool) or not isinstance(card_id, int) or card_id < 1:
        raise AppError(400, "cardId invalido")
    card = await cards.get_card(user.customer_id, card_id)
    if card is None:
        raise AppError(404, "cartao nao encontrado")
    if card.status != "active":
        raise AppError(403, "cartao bloqueado")

    destination = body.get("destIdentifier")
    merchant = body.get("billerName")
    amount_cents = body.get("amountCents")
    if destination != cards.biller_account_number:
        raise AppError(400, "pagamentos NFC demonstrativos so aceitam o destino de lojista configurado")
    if not isinstance(merchant, str) or not merchant.strip():
        raise AppError(400, "nome do lojista obrigatorio")

    command = parse_transfer_payload(
        {"destIdentifier": destination, "amountCents": amount_cents, "billerName": merchant.strip()},
        idempotency_key=request.headers.get("idempotency-key"),
    )
    if command is None:
        raise service.reject_invalid_payload(user.customer_id)
    receipt = await service.transfer(user.customer_id, command)
    result = transfer_json(receipt)
    result.update({"cardId": card.id, "kind": "nfc_demo_payment", "merchant": merchant.strip()})
    return JSONResponse(result, status_code=201)

# Recursos de segurança da conta e agendamentos, executados sobre o mesmo banco MariaDB.
router.include_router(banking_extras_router)
