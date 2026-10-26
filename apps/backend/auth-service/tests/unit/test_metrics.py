from prometheus_client import CollectorRegistry, generate_latest

from auth_service.metrics import PrometheusAuthMetrics


def test_login_counter_series_are_present_before_first_attempt() -> None:
    registry = CollectorRegistry()
    PrometheusAuthMetrics(registry)

    text = generate_latest(registry).decode("utf-8")

    assert 'bank_login_attempts_total{result="success"} 0.0' in text
    assert 'bank_login_attempts_total{result="failure"} 0.0' in text
