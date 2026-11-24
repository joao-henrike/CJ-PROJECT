"""Montagem do aplicativo FastAPI do accounts-api."""

import asyncio
import base64
import hashlib
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from cryptography.fernet import Fernet

from fastapi import FastAPI
from prometheus_client import Counter, Gauge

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
from accounts_api.repositories import MariaDBAccountsDatabase
from accounts_api.pix import PixService
from accounts_api.routes import router
from accounts_api.admin import router as admin_router
from accounts_api.services import AccountsService
from accounts_api.settings import AccountsSettings
from accounts_api.pqc import configured_signer
from accounts_api.banking_extras import scheduled_transfer_worker


def create_app(settings: AccountsSettings) -> FastAPI:
    registry = create_registry()
    secret = settings.jwt_secret.get_secret_value()
    warn_if_secret_is_weak(secret)
    signer = configured_signer()
    scheduled_jobs = Counter("bank_scheduled_jobs_processed", "Scheduled jobs committed (executed or failed)", registry=registry)
    scheduled_errors = Counter("bank_scheduled_worker_errors", "Failed scheduled worker cycles", registry=registry)
    pqc_enabled = Gauge("cjbank_pqc_receipt_enabled", "Receipt signing enabled", registry=registry)
    pqc_enabled.set(int(signer is not None))
    pqc_events = Counter("cjbank_pqc_receipts", "Receipt attestation requests", ["result"], registry=registry)
    for result in ("signed", "error", "disabled"):
        pqc_events.labels(result)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        pool = create_pool(settings, application_name=SERVICE_NAME, registry=registry)
        await pool.open()
        try:
            await wait_for_db(pool)
        except DatabaseUnavailableError as exc:
            log_event("startup_error", level="fatal", error=error_message(exc))
            await pool.close()
            raise
        app.state.pool = pool
        app.state.jwt_secret = secret
        encryption_source = os.getenv("MFA_ENCRYPTION_KEY") or secret
        app.state.mfa_cipher = Fernet(base64.urlsafe_b64encode(hashlib.sha256(encryption_source.encode()).digest()))
        database = MariaDBAccountsDatabase(pool)
        account_service = AccountsService(
            database,
            PrometheusTransferMetrics(registry),
            billers_account_number=settings.billers_account_number,
        )
        app.state.service = account_service
        app.state.pix_service = PixService(database, account_service)
        app.state.cards_service = CardsService(database, biller_account_number=settings.billers_account_number)
        app.state.schedule_batch_size = settings.schedule_batch_size
        app.state.schedule_poll_seconds = settings.schedule_poll_seconds
        app.state.scheduled_jobs = scheduled_jobs
        app.state.scheduled_errors = scheduled_errors
        worker = asyncio.create_task(scheduled_transfer_worker(app), name="scheduled-transfer-worker")
        log_event("startup", port=settings.port)
        try:
            yield
        finally:
            worker.cancel()
            try:
                await worker
            except asyncio.CancelledError:
                pass
            await pool.close()

    http_metrics = HttpMetrics(SERVICE_NAME, registry)
    # Bounded route/status labels; expose actual zero counters before the first scrape.
    # Do not observe artificial durations or increment request counters here.
    for route in ("/pqc/receipt-key", "/transactions/:id/signed-receipt"):
        for status in (200, 400, 401, 403, 404, 429, 500, 503):
            http_metrics.initialize(route, "GET", status)
    app = build_app(service=SERVICE_NAME, lifespan=lifespan, http_metrics=http_metrics, max_inflight_requests=settings.max_inflight_requests)
    app.state.tokens = TokenService(secret)
    app.state.receipt_signer = signer
    app.state.pqc_events = pqc_events
    app.include_router(metrics_router(registry))
    app.include_router(router)
    app.include_router(admin_router)
    return app
