"""Montagem do aplicativo FastAPI do payments-service."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from aurora_common.jsonlog import log_event
from aurora_common.metrics import HttpMetrics, create_registry
from aurora_common.web import build_app, metrics_router

from payments_service import SERVICE_NAME
from payments_service.accounts_client import HttpAccountsClient
from payments_service.metrics import PrometheusPaymentMetrics
from payments_service.routes import router
from payments_service.services import PaymentService
from payments_service.settings import PaymentsSettings

CONNECT_TIMEOUT_SECONDS = 3.0


def create_app(settings: PaymentsSettings, *, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` permite substituir a rede (ex.: `httpx.MockTransport`) nos testes."""
    registry = create_registry()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        http = httpx.AsyncClient(
            base_url=settings.accounts_api_url,
            timeout=httpx.Timeout(settings.accounts_api_timeout_seconds, connect=CONNECT_TIMEOUT_SECONDS),
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
            transport=transport,
        )
        app.state.service = PaymentService(
            HttpAccountsClient(http),
            PrometheusPaymentMetrics(registry),
            billers_account_number=settings.billers_account_number,
        )
        log_event("startup", port=settings.port)
        try:
            yield
        finally:
            await http.aclose()

    app = build_app(service=SERVICE_NAME, lifespan=lifespan, http_metrics=HttpMetrics(SERVICE_NAME, registry), max_inflight_requests=settings.max_inflight_requests)
    app.include_router(metrics_router(registry))
    app.include_router(router)
    return app
