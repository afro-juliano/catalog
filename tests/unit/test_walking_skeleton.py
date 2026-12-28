import json
import logging
from typing import cast

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from catalog.config import Settings
from catalog.db.session import CatalogCounts
from catalog.logging import JsonFormatter, request_id_context, sanitize_log_fields
from catalog.main import create_app


class FakeDatabase:
    def __init__(
        self,
        *,
        healthy: bool = True,
        counts: CatalogCounts | None = None,
    ) -> None:
        self.healthy = healthy
        self.counts = counts or CatalogCounts(categories=2, products=3)

    def check_health(self) -> bool:
        return self.healthy

    def get_counts(self) -> CatalogCounts:
        if not self.healthy:
            raise OperationalError("SELECT 1", {}, Exception("connection failed"))
        return self.counts

    def dispose(self) -> None:
        return None


def make_client(*, healthy: bool = True) -> TestClient:
    settings = Settings(APP_ENV="test", APP_VERSION="0.1.0", LOG_LEVEL="INFO")
    application = create_app(settings=settings, database=FakeDatabase(healthy=healthy))
    return TestClient(application)


def test_health_live_succeeds_even_when_database_is_unavailable() -> None:
    with make_client(healthy=False) as client:
        response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers.get("X-Request-ID")


def test_health_ready_reflects_database_availability() -> None:
    with make_client(healthy=True) as healthy_client:
        ok_response = healthy_client.get("/health/ready")
    assert ok_response.status_code == 200
    assert ok_response.json() == {"status": "ready", "database": "ok"}

    with make_client(healthy=False) as unhealthy_client:
        err_response = unhealthy_client.get("/health/ready")
    assert err_response.status_code == 503
    assert err_response.json() == {"status": "unavailable", "database": "error"}


def test_status_and_openapi_contract() -> None:
    with make_client(healthy=True) as client:
        status_response = client.get("/api/v1/status")
        openapi_response = client.get("/openapi.json")
    assert status_response.status_code == 200
    assert status_response.json() == {
        "status": "ok",
        "environment": "test",
        "version": "0.1.0",
        "categories_count": 2,
        "products_count": 3,
    }
    assert openapi_response.status_code == 200
    paths = openapi_response.json()["paths"]
    assert "/health/live" in paths
    assert "/health/ready" in paths
    assert "/api/v1/status" in paths


def test_home_page_renders_html_and_serves_static_css() -> None:
    with make_client(healthy=True) as client:
        html_response = client.get("/")
        css_response = client.get("/static/styles.css")
        htmx_response = client.get("/static/vendor/htmx-2.0.4.min.js")
    assert html_response.status_code == 200
    assert "text/html" in html_response.headers["content-type"]
    assert "Catálogo de Produtos" in html_response.text
    assert "/static/vendor/htmx-2.0.4.min.js" in html_response.text
    assert css_response.status_code == 200
    assert "text/css" in css_response.headers["content-type"]
    assert htmx_response.status_code == 200
    assert "javascript" in htmx_response.headers["content-type"]


def test_request_id_propagation_and_sanitization() -> None:
    with make_client(healthy=True) as client:
        preserved = client.get("/health/live", headers={"X-Request-ID": "req-123_abc"})
        replaced = client.get("/health/live", headers={"X-Request-ID": "invalid value\nheader"})
    assert preserved.headers["X-Request-ID"] == "req-123_abc"
    assert replaced.headers["X-Request-ID"] != "invalid value\nheader"
    assert len(replaced.headers["X-Request-ID"]) == 36


def test_metrics_endpoint_exposes_red_series() -> None:
    with make_client(healthy=True) as client:
        client.get("/health/live")
        metrics_response = client.get("/metrics")
    assert metrics_response.status_code == 200
    assert metrics_response.headers["content-type"].startswith("text/plain")
    body = metrics_response.text
    assert 'catalog_app_info{version="0.1.0",environment="test"} 1' in body
    assert 'catalog_http_requests_total{method="GET",path="/health/live",status="200"} 1' in body
    assert 'catalog_http_request_duration_seconds_count{method="GET",path="/health/live"} 1' in body


def test_json_formatter_includes_request_id_and_redacts_secrets() -> None:
    token = request_id_context.set("req-log-42")
    try:
        record = logging.LogRecord(
            name="catalog.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="request_handled",
            args=(),
            exc_info=None,
        )
        record.extra_fields = {
            "authorization": "Bearer super-secret",
            "database_url": "postgresql+psycopg://user:pass@postgres:5432/catalog",
            "nested": {"token": "abc", "safe": "ok"},
        }
        payload = cast(dict[str, object], json.loads(JsonFormatter().format(record)))
    finally:
        request_id_context.reset(token)

    assert payload["request_id"] == "req-log-42"
    assert payload["authorization"] == "[REDACTED]"
    assert payload["database_url"] == "[REDACTED]"
    assert payload["nested"] == {"token": "[REDACTED]", "safe": "ok"}
    assert sanitize_log_fields({"password": "123", "status": 200}) == {
        "password": "[REDACTED]",
        "status": 200,
    }
