"""Deterministic no-network tests of admission control; no load on a live stack."""
import asyncio

from aurora_common.asgi import AdmissionControlMiddleware
from aurora_common.metrics import HttpMetrics, create_registry, render_metrics


def test_admission_keeps_health_available_and_releases_slot():
    async def scenario():
        entered = asyncio.Event()
        release = asyncio.Event()
        registry = create_registry()
        metrics = HttpMetrics("accounts-api", registry)

        async def app(scope, receive, send):
            if scope["path"] == "/work":
                entered.set()
                await release.wait()
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        middle = AdmissionControlMiddleware(app, limit=1, recorder=metrics)

        async def call(path):
            messages = []

            async def send(message):
                messages.append(message)

            async def receive():
                return {"type": "http.request", "body": b""}

            await middle({"type": "http", "path": path, "method": "GET"}, receive, send)
            return messages

        first = asyncio.create_task(call("/work"))
        try:
            await asyncio.wait_for(entered.wait(), timeout=2)
            assert (await call("/work"))[0]["status"] == 503
            assert (await call("/health"))[0]["status"] == 200
            assert (await call("/metrics"))[0]["status"] == 200
        finally:
            release.set()
            await first
        assert (await call("/work"))[0]["status"] == 200
        assert middle.active == 0
        raw, _ = render_metrics(registry)
        assert b'bank_http_overload_rejections_total{servico="accounts-api"} 1.0' in raw

    asyncio.run(scenario())
