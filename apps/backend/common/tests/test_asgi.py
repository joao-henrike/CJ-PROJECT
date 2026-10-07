"""Middlewares ASGI exercitados com um app escrito à mão (sem FastAPI)."""

import unittest
from types import SimpleNamespace

from aurora_common.asgi import (
    BodySizeLimitMiddleware,
    HttpMetricsMiddleware,
    express_style_path,
    route_label,
)


class Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, int, float]] = []

    def observe(self, route: str, method: str, status: int, seconds: float) -> None:
        self.calls.append((route, method, status, seconds))


def make_scope(method: str = "GET", path: str = "/", headers: list[tuple[bytes, bytes]] | None = None, **extra):
    return {"type": "http", "method": method, "path": path, "headers": headers or [], **extra}


async def call(app, scope, chunks: list[bytes] | None = None):
    """Executa o app e devolve (mensagens enviadas)."""
    pending = [
        {"type": "http.request", "body": chunk, "more_body": index < len(chunks or [b""]) - 1}
        for index, chunk in enumerate(chunks or [b""])
    ]
    sent: list[dict] = []

    async def receive():
        return pending.pop(0) if pending else {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    await app(scope, receive, send)
    return sent


async def respond(status: int, body: bytes = b"{}"):
    return [
        {"type": "http.response.start", "status": status, "headers": []},
        {"type": "http.response.body", "body": body},
    ]


def make_app(status: int = 200, *, route_path: str | None = None, consume_body: bool = False, boom: bool = False):
    async def app(scope, receive, send):
        if scope["type"] != "http":
            return
        if route_path:
            scope["route"] = SimpleNamespace(path=route_path)  # como o APIRoute do FastAPI faz
        if boom:
            raise RuntimeError("falha no handler")
        if consume_body:
            while (await receive()).get("more_body"):
                pass
        for message in await respond(status):
            await send(message)

    return app


class RouteLabelTests(unittest.TestCase):
    def test_estilo_express(self) -> None:
        self.assertEqual(express_style_path("/lookup/{identifier}"), "/lookup/:identifier")
        self.assertEqual(express_style_path("/transactions/{id}"), "/transactions/:id")
        self.assertEqual(express_style_path("/files/{rest:path}"), "/files/:rest")
        self.assertEqual(express_style_path("/balance/me"), "/balance/me")

    def test_sem_rota_casada_usa_rotulo_fixo(self) -> None:
        self.assertEqual(route_label({}), "unmatched")
        self.assertEqual(route_label({"route": SimpleNamespace(path=None)}), "unmatched")


class HttpMetricsMiddlewareTests(unittest.IsolatedAsyncioTestCase):
    async def test_registra_rota_metodo_status_e_duracao(self) -> None:
        recorder = Recorder()
        app = HttpMetricsMiddleware(make_app(201, route_path="/lookup/{identifier}"), recorder)
        await call(app, make_scope("POST", "/lookup/abc"))
        ((route, method, status, seconds),) = recorder.calls
        self.assertEqual((route, method, status), ("/lookup/:identifier", "POST", 201))
        self.assertGreaterEqual(seconds, 0)

    async def test_404_nao_cria_serie_por_path(self) -> None:
        recorder = Recorder()
        app = HttpMetricsMiddleware(make_app(404), recorder)
        for path in ("/a", "/b", "/wp-admin.php?x=1"):
            await call(app, make_scope("GET", path))
        self.assertEqual({c[0] for c in recorder.calls}, {"unmatched"})

    async def test_health_e_metrics_tambem_sao_contados(self) -> None:
        recorder = Recorder()
        for path in ("/health", "/metrics"):
            app = HttpMetricsMiddleware(make_app(200, route_path=path), recorder)
            await call(app, make_scope("GET", path))
        self.assertEqual([c[0] for c in recorder.calls], ["/health", "/metrics"])

    async def test_excecao_antes_de_responder_conta_como_500_e_propaga(self) -> None:
        recorder = Recorder()
        app = HttpMetricsMiddleware(make_app(boom=True, route_path="/transfers"), recorder)
        with self.assertRaises(RuntimeError):
            await call(app, make_scope("POST", "/transfers"))
        self.assertEqual(recorder.calls[0][:3], ("/transfers", "POST", 500))

    async def test_lifespan_passa_direto_sem_registrar(self) -> None:
        recorder = Recorder()
        seen = []

        async def inner(scope, receive, send):
            seen.append(scope["type"])

        await HttpMetricsMiddleware(inner, recorder)({"type": "lifespan"}, None, None)
        self.assertEqual(seen, ["lifespan"])
        self.assertEqual(recorder.calls, [])


class BodySizeLimitTests(unittest.IsolatedAsyncioTestCase):
    async def test_content_length_acima_do_limite_da_413_sem_chamar_o_app(self) -> None:
        called = []

        async def inner(scope, receive, send):
            called.append(True)

        app = BodySizeLimitMiddleware(inner, max_bytes=10)
        sent = await call(app, make_scope("POST", "/", [(b"content-length", b"11")]), [b"x" * 11])
        self.assertEqual(sent[0]["status"], 413)
        self.assertEqual(sent[1]["body"], b'{"error":"payload muito grande"}')
        self.assertEqual(called, [])

    async def test_corpo_em_chunks_sem_content_length_tambem_e_barrado(self) -> None:
        app = BodySizeLimitMiddleware(make_app(200, consume_body=True), max_bytes=10)
        sent = await call(app, make_scope("POST", "/"), [b"x" * 6, b"x" * 6])
        self.assertEqual(sent[0]["status"], 413)

    async def test_corpo_dentro_do_limite_passa(self) -> None:
        app = BodySizeLimitMiddleware(make_app(200, consume_body=True), max_bytes=10)
        sent = await call(app, make_scope("POST", "/", [(b"content-length", b"10")]), [b"x" * 10])
        self.assertEqual(sent[0]["status"], 200)

    async def test_content_length_invalido_nao_derruba(self) -> None:
        app = BodySizeLimitMiddleware(make_app(200), max_bytes=10)
        sent = await call(app, make_scope("POST", "/", [(b"content-length", b"abc")]))
        self.assertEqual(sent[0]["status"], 200)


if __name__ == "__main__":
    unittest.main()
