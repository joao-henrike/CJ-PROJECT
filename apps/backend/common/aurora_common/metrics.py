"""Métricas Prometheus: mesmos nomes, labels e buckets que os serviços Node expunham.

O dashboard do Grafana, os alertas e o autoscaler dependem de
`bank_http_requests_total` / `bank_http_request_duration_seconds` com os labels
`servico`, `rota`, `metodo` e `status`. As métricas de runtime agora seguem os
nomes padrão do Python (`process_*`, `python_*`) em vez dos `bank_process_*` /
`nodejs_*` do prom-client — nenhum painel ou alerta os utiliza.
"""

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    GCCollector,
    Gauge,
    Histogram,
    PlatformCollector,
    ProcessCollector,
    disable_created_metrics,
    generate_latest,
)

# O prom-client não expõe as séries `*_created`; mantém a exposição idêntica.
disable_created_metrics()

HTTP_DURATION_BUCKETS = (0.01, 0.05, 0.1, 0.3, 0.5, 1, 2, 5)
_HTTP_LABELS = ("servico", "rota", "metodo", "status")


def create_registry() -> CollectorRegistry:
    """Registro próprio por aplicação (evita séries duplicadas ao recriar o app em testes)."""
    registry = CollectorRegistry()
    ProcessCollector(registry=registry)
    PlatformCollector(registry=registry)
    GCCollector(registry=registry)
    return registry


class HttpMetrics:
    """Contador e histograma de requisições HTTP de um serviço."""

    def __init__(self, service: str, registry: CollectorRegistry) -> None:
        self._service = service
        self.inflight = Gauge("bank_http_inflight_requests", "Active admitted HTTP requests", ["servico"], registry=registry).labels(servico=service)
        self.rejected = Counter("bank_http_overload_rejections_total", "HTTP requests rejected by admission control", ["servico"], registry=registry).labels(servico=service)
        self.capacity = Gauge("bank_http_inflight_capacity", "Maximum admitted HTTP requests per replica", ["servico"], registry=registry).labels(servico=service)
        self._workload = Counter(
            "bank_http_workload_requests_total",
            "Completed HTTP requests excluding health and metrics endpoints",
            ["servico"],
            registry=registry,
        ).labels(servico=service)
        self._duration = Histogram(
            "bank_http_request_duration_seconds",
            "Duracao das requisicoes HTTP em segundos",
            _HTTP_LABELS,
            buckets=HTTP_DURATION_BUCKETS,
            registry=registry,
        )
        self._total = Counter(
            "bank_http_requests_total",
            "Total de requisicoes HTTP recebidas",
            _HTTP_LABELS,
            registry=registry,
        )

    def initialize(self, route: str, method: str, status: int) -> None:
        """Register a known bounded label set without recording any request."""
        labels = {"servico": self._service, "rota": route, "metodo": method, "status": str(status)}
        self._duration.labels(**labels)
        self._total.labels(**labels)

    def observe(self, route: str, method: str, status: int, seconds: float) -> None:
        labels = {"servico": self._service, "rota": route, "metodo": method, "status": str(status)}
        self._duration.labels(**labels).observe(seconds)
        self._total.labels(**labels).inc()
        if route not in ("/health", "/metrics"):
            self._workload.inc()


def render_metrics(registry: CollectorRegistry) -> tuple[bytes, str]:
    """Corpo e Content-Type da exposição em texto do Prometheus."""
    return generate_latest(registry), CONTENT_TYPE_LATEST
