"""Montagem do aplicativo FastAPI do auth-service."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from aurora_common.db import create_pool
from aurora_common.dbcheck import DatabaseUnavailableError, wait_for_db
from aurora_common.errors import error_message
from aurora_common.jsonlog import log_event
from aurora_common.metrics import HttpMetrics, create_registry
from aurora_common.security import TokenService, warn_if_secret_is_weak
from aurora_common.web import build_app, metrics_router

from auth_service import SERVICE_NAME
from auth_service.email_verification import EmailSignupService, SMTPEmailSender
from auth_service.google_client import GoogleOAuthClient
from auth_service.google_oauth import GoogleIdTokenVerifier, jwks_key_resolver
from auth_service.metrics import PrometheusAuthMetrics
from auth_service.passwords import BcryptPasswordHasher
from auth_service.ports import GoogleIdentityProvider
from auth_service.repositories import MariaDBAuthDatabase
from auth_service.routes import router
from auth_service.services import AuthService
from auth_service.settings import AuthSettings

GOOGLE_HTTP_TIMEOUT_SECONDS = 10.0


def _build_google(settings: AuthSettings, http: httpx.AsyncClient) -> GoogleIdentityProvider | None:
    client_id = settings.google_client_id
    client_secret = settings.google_client_secret.get_secret_value() if settings.google_client_secret else None
    callback_url = settings.google_callback_url
    if not (client_id and client_secret and callback_url):
        return None
    return GoogleOAuthClient(
        client_id=client_id,
        client_secret=client_secret,
        callback_url=callback_url,
        http=http,
        verifier=GoogleIdTokenVerifier(client_id, jwks_key_resolver()),
    )


def create_app(settings: AuthSettings) -> FastAPI:
    registry = create_registry()
    secret = settings.jwt_secret.get_secret_value()
    warn_if_secret_is_weak(secret)
    if not settings.google_enabled:
        log_event(
            "google_oauth_disabled",
            level="warn",
            reason="GOOGLE_CLIENT_ID/GOOGLE_CLIENT_SECRET/GOOGLE_CALLBACK_URL ausentes — "
            "login com Google desativado ate serem configurados",
        )

    tokens = TokenService(secret, settings.jwt_expires_in)
    hasher = BcryptPasswordHasher()
    metrics = PrometheusAuthMetrics(registry)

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

        http = httpx.AsyncClient(timeout=httpx.Timeout(GOOGLE_HTTP_TIMEOUT_SECONDS))
        app.state.pool = pool
        app.state.service = AuthService(
            db=MariaDBAuthDatabase(pool),
            hasher=hasher,
            tokens=tokens,
            metrics=metrics,
            google=_build_google(settings, http) if settings.google_enabled else None,
            portal_base_url=settings.portal_base_url,
            email_signup_required=settings.email_signup_required,
        )
        app.state.email_signups = EmailSignupService(
            auth=app.state.service,
            db=MariaDBAuthDatabase(pool),
            hasher=hasher,
            sender=SMTPEmailSender(
                host=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_username,
                password=settings.smtp_password.get_secret_value() if settings.smtp_password else None,
                from_email=settings.smtp_from_email,
                security=settings.smtp_security,
            ),
            code_secret=secret,
        )
        log_event("startup", port=settings.port)
        try:
            yield
        finally:
            await http.aclose()
            await pool.close()

    app = build_app(service=SERVICE_NAME, lifespan=lifespan, http_metrics=HttpMetrics(SERVICE_NAME, registry), max_inflight_requests=settings.max_inflight_requests)
    app.state.tokens = tokens
    app.include_router(metrics_router(registry))
    app.include_router(router)
    return app
