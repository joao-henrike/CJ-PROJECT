"""Montagem do aplicativo FastAPI do accounts-api."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from aurora_common.db import create_pool
from aurora_common.dbcheck import DatabaseUnavailableError, wait_for_db
from aurora_common.errors import error_message
from aurora_common.jsonlog import log_event
from aurora_common.metrics import HttpMetrics, create_registry
from aurora_common.security import TokenService, warn_if_secret_is_weak
from aurora_common.web import build_app, metrics_router

from accounts_api import SERVICE_NAME
from accounts_api.cards import CardsService
from accounts_api.metrics import PrometheusTransferMetrics
from accounts_api.repositories import PostgresAccountsDatabase
from accounts_api.pix import PixService
from accounts_api.routes import router
from accounts_api.services import AccountsService
from accounts_api.settings import AccountsSettings


def create_app(settings: AccountsSettings) -> FastAPI:
    registry = create_registry()
    secret = settings.jwt_secret.get_secret_value()
    warn_if_secret_is_weak(secret)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        pool = create_pool(settings, application_name=SERVICE_NAME)
        await pool.open()
        try:
            await wait_for_db(pool)
        except DatabaseUnavailableError as exc:
            log_event("startup_error", level="fatal", error=error_message(exc))
            await pool.close()
            raise
        app.state.pool = pool
        database = PostgresAccountsDatabase(pool)
        account_service = AccountsService(
            database,
            PrometheusTransferMetrics(registry),
            billers_account_number=settings.billers_account_number,
        )
        app.state.service = account_service
        app.state.pix_service = PixService(database, account_service)
        app.state.cards_service = CardsService(database, biller_account_number=settings.billers_account_number)
        log_event("startup", port=settings.port)
        try:
            yield
        finally:
            await pool.close()

    app = build_app(service=SERVICE_NAME, lifespan=lifespan, http_metrics=HttpMetrics(SERVICE_NAME, registry))
    app.state.tokens = TokenService(secret)
    app.include_router(metrics_router(registry))
    app.include_router(router)
    return app
