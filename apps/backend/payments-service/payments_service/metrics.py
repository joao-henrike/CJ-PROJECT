from prometheus_client import CollectorRegistry, Counter


class PrometheusPaymentMetrics:
    """Implementa `PaymentMetrics` com o contador `bank_payments_total{status}`."""

    def __init__(self, registry: CollectorRegistry) -> None:
        self._payments = Counter(
            "bank_payments_total",
            "Total de pagamentos processados, por status",
            ["status"],
            registry=registry,
        )

        for status in ("success", "failed"):
            self._payments.labels(status=status)

    def payment(self, status: str) -> None:
        self._payments.labels(status=status).inc()
