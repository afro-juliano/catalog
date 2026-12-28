import os

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("CATALOG_BASE_URL", "http://catalog-web:8000")


def test_walking_skeleton_renders_in_chromium_and_exposes_operational_endpoints() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=["--disable-dev-shm-usage"])
        try:
            context = browser.new_context()
            page = context.new_page()

            response = page.goto(f"{BASE_URL}/", wait_until="networkidle")
            assert response is not None
            assert response.status == 200
            assert response.headers.get("x-request-id")
            assert page.title() == "Catálogo de Produtos"
            assert page.locator("h1.brand").text_content() == "Catálogo de Produtos"

            live = context.request.get(f"{BASE_URL}/health/live")
            assert live.status == 200
            assert live.json() == {"status": "ok"}

            ready = context.request.get(f"{BASE_URL}/health/ready")
            assert ready.status == 200
            assert ready.json() == {"status": "ready", "database": "ok"}

            api_status = context.request.get(f"{BASE_URL}/api/v1/status")
            assert api_status.status == 200
            payload = api_status.json()
            assert payload["status"] == "ok"
            assert payload["categories_count"] == 4
            assert payload["products_count"] == 16

            metrics = context.request.get(f"{BASE_URL}/metrics")
            assert metrics.status == 200
            assert "catalog_http_requests_total" in metrics.text()
            assert "catalog_product_searches_total" in metrics.text()

            openapi = context.request.get(f"{BASE_URL}/openapi.json")
            assert openapi.status == 200
            paths = openapi.json()["paths"]
            assert "/api/v1/status" in paths
            assert "/api/v1/categories" in paths
            assert "/api/v1/products" in paths
            assert "/api/v1/products/{slug}" in paths
        finally:
            browser.close()
