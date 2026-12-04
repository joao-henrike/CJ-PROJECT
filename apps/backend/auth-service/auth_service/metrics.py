from prometheus_client import CollectorRegistry, Counter


class PrometheusAuthMetrics:
    """Implementa `AuthMetrics`: `bank_login_attempts_total` e `bank_signups_total`."""

    def __init__(self, registry: CollectorRegistry) -> None:
        self._logins = Counter(
            "bank_login_attempts_total",
            "Total de tentativas de login, por resultado",
            ["result"],
            registry=registry,
        )
        # Expose the bounded login outcomes even before the first attempt.
        # A newly started process has zero events, not a missing time series.
        for result in ("success", "failure"):
            self._logins.labels(result=result)
        self._signups = Counter(
            "bank_signups_total",
            "Total de cadastros de novos clientes, por metodo e resultado",
            ["provider", "result"],
            registry=registry,
        )

    def login_attempt(self, result: str) -> None:
        self._logins.labels(result=result).inc()

    def signup(self, provider: str, result: str) -> None:
        self._signups.labels(provider=provider, result=result).inc()
