"""Middlewares ASGI puros (sem FastAPI/Prometheus): fáceis de testar isoladamente."""

import re
import time
from typing import Any, Protocol

Scope = dict[str, Any]
Message = dict[str, Any]

# Rotas não casadas (404) usam um rótulo fixo. O Node usava o path cru, o que
# deixava qualquer scanner criar séries Prometheus ilimitadas (cardinalidade).
UNMATCHED_ROUTE = "unmatched"

DEFAULT_MAX_BODY_BYTES = 100 * 1024  # mesmo limite padrão do express.json()

_PATH_PARAM = re.compile(r"\{([^}:]+)(?::[^}]*)?\}")


def express_style_path(route_path: str) -> str:
    """`/lookup/{identifier}` -> `/lookup/:identifier`, o formato do label `rota` no Node."""
    return _PATH_PARAM.sub(r":\1", route_path)


def route_label(scope: Scope) -> str:
    route = scope.get("route")  # preenchido pelo roteador do FastAPI ao casar a rota
    path = getattr(route, "path", None)
    return express_style_path(path) if isinstance(path, str) else UNMATCHED_ROUTE


class HttpMetricsRecorder(Protocol):
    def observe(self, route: str, method: str, status: int, seconds: float) -> None: ...


class HttpMetricsMiddleware:
    """Registra contagem e duração de TODA requisição HTTP (inclui /health e /metrics).

    As métricas HTTP gerais incluem todas as rotas. O contador de workload
    separado exclui /health e /metrics para orientar o autoscaler.
    """

    def __init__(self, app: Any, recorder: HttpMetricsRecorder) -> None:
        self.app = app
        self._recorder = recorder

    async def __call__(self, scope: Scope, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        status_code: int | None = None

        async def capture_status(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture_status)
        except Exception:
            if status_code is None:
                status_code = 500  # falha antes de responder: quem responde é o ServerErrorMiddleware
            raise
        finally:
            if status_code is not None:
                self._recorder.observe(
                    route_label(scope), scope["method"], status_code, time.perf_counter() - started
                )


class _BodyTooLarge(Exception):
    pass


class BodySizeLimitMiddleware:
    """Rejeita corpos acima do limite com 413, antes de carregá-los em memória."""

    def __init__(self, app: Any, max_bytes: int = DEFAULT_MAX_BODY_BYTES) -> None:
        self.app = app
        self._max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        declared = _declared_content_length(scope)
        if declared is not None and declared > self._max_bytes:
            await _send_payload_too_large(send)
            return

        received = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self._max_bytes:
                    raise _BodyTooLarge
            return message

        async def track_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, track_send)
        except _BodyTooLarge:
            if response_started:
                raise
            await _send_payload_too_large(send)


def _declared_content_length(scope: Scope) -> int | None:
    for name, value in scope.get("headers", []):
        if name == b"content-length":
            try:
                return int(value)
            except ValueError:
                return None
    return None


async def _send_payload_too_large(send: Any) -> None:
    body = b'{"error":"payload muito grande"}'
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"connection", b"close"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class AdmissionControlMiddleware:
    """Bound work per event loop; overload is rejected before business logic.

    Single worker per container. The counter operations have no await between
    checking and incrementing; health/metrics remain available during saturation.
    """
    def __init__(self, app: Any, limit: int, recorder: Any) -> None:
        self.app = app
        self.limit = limit
        self.active = 0
        self.recorder = recorder
        recorder.capacity.set(limit)

    async def __call__(self, scope: Scope, receive: Any, send: Any) -> None:
        if scope["type"] != "http" or scope.get("path") in ("/health", "/metrics"):
            await self.app(scope, receive, send)
            return
        if self.active >= self.limit:
            self.recorder.rejected.inc()
            body = b'{"error":"servico temporariamente sobrecarregado"}'
            await send({"type": "http.response.start", "status": 503, "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"retry-after", b"1"),
            ]})
            await send({"type": "http.response.body", "body": body})
            return
        self.active += 1
        self.recorder.inflight.inc()
        try:
            await self.app(scope, receive, send)
        finally:
            self.active -= 1
            self.recorder.inflight.dec()
