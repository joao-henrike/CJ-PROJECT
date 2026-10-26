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
        self._signups = Counter(
            "bank_signups_total",
            "Total de cadastros de novos clientes, por metodo e resultado",
            ["provider", "result"],
            registry=registry,
        )
        # Pre-create bounded label series so Prometheus observes the zero baseline
        # before the first failure burst (otherwise an early counter jump can be missed).
        for result in ("success", "failure"):
            self._logins.labels(result=result)
        for provider in ("local", "google"):
            for result in ("success", "failure"):
                self._signups.labels(provider=provider, result=result)

    def login_attempt(self, result: str) -> None:
        self._logins.labels(result=result).inc()

    def signup(self, provider: str, result: str) -> None:
        self._signups.labels(provider=provider, result=result).inc()
