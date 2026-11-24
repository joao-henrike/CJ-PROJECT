from prometheus_client import CollectorRegistry, Counter


class PrometheusTransferMetrics:
    """Implementa `TransferMetrics` com o contador `bank_transfers_total{status}`."""

    def __init__(self, registry: CollectorRegistry) -> None:
        self._transfers = Counter(
            "bank_transfers_total",
            "Total de transferencias processadas, por status",
            ["status"],
            registry=registry,
        )

        for status in ("success", "failed"):
            self._transfers.labels(status=status)

    def record_transfer(self, status: str) -> None:
        self._transfers.labels(status=status).inc()
