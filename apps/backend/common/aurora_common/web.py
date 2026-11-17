"""Montagem comum dos aplicativos FastAPI: erros no formato `{"error": ...}`, middlewares e /metrics."""

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from prometheus_client import CollectorRegistry
from starlette.exceptions import HTTPException as StarletteHTTPException

from aurora_common.asgi import AdmissionControlMiddleware, BodySizeLimitMiddleware, HttpMetricsMiddleware, route_label
from aurora_common.errors import INTERNAL_ERROR_MESSAGE, AppError, error_message
from aurora_common.jsonlog import log_event
from aurora_common.metrics import HttpMetrics, render_metrics
from aurora_common.netutil import choose_client_ip, json_object_from_body

ROUTE_NOT_FOUND_MESSAGE = "rota nao encontrada"


def build_app(
    *,
    service: str,
    lifespan: Callable[[FastAPI], Any],
    http_metrics: HttpMetrics,
    max_inflight_requests: int = 64,
) -> FastAPI:
    """Cria o app com o que é comum aos três serviços.

    - Sem /docs, /redoc e /openapi.json: a API não os expunha e não devem vazar.
    - Sem redirecionamento de barra final: o 307 carregaria o host interno
      (ex.: `accounts-api:3000`) na resposta pelo gateway.
    """
    app = FastAPI(
        title=service,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )
    install_error_handlers(app)
    # O último adicionado é o mais externo: métricas enxergam também os 413.
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(AdmissionControlMiddleware, limit=max_inflight_requests, recorder=http_metrics)
    app.add_middleware(HttpMetricsMiddleware, recorder=http_metrics)
    return app


def install_error_handlers(app: FastAPI) -> None:
    """Toda resposta de erro tem o formato `{"error": <mensagem>}` que o frontend espera."""

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse({"error": exc.message}, status_code=exc.status_code)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        # O Express respondia 404 também para método errado em rota existente.
        if exc.status_code in (404, 405):
            return JSONResponse({"error": ROUTE_NOT_FOUND_MESSAGE}, status_code=404)
        return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, __: RequestValidationError) -> JSONResponse:
        return JSONResponse({"error": "requisicao invalida"}, status_code=400)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # `route` (modelo, ex.: /lookup/{identifier}) e não o path: o path pode conter CPF/e-mail.
        log_event(
            "unhandled_error",
            level="error",
            method=request.method,
            route=route_label(request.scope),
            error=error_message(exc),
        )
        return JSONResponse({"error": INTERNAL_ERROR_MESSAGE}, status_code=500)


def metrics_router(registry: CollectorRegistry) -> APIRouter:
    router = APIRouter()

    @router.get("/metrics")
    async def metrics() -> Response:
        body, content_type = render_metrics(registry)
        return Response(content=body, media_type=content_type)

    return router


async def read_json_object(request: Request) -> dict[str, Any]:
    """Corpo da requisição como objeto JSON (ver `json_object_from_body`)."""
    return json_object_from_body(request.headers.get("content-type"), await request.body())


def client_ip(request: Request) -> str | None:
    peer = request.client.host if request.client else None
    return choose_client_ip(request.headers.get("x-real-ip"), peer)
