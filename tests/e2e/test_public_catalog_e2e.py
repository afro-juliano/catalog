import os

from playwright.sync_api import Request, sync_playwright

BASE_URL = os.environ.get("CATALOG_BASE_URL", "http://catalog-web:8000")


def test_public_catalog_search_filters_pagination_htmx_and_product_details() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=["--disable-dev-shm-usage"])
        try:
            context = browser.new_context()
            page = context.new_page()

            page_errors: list[str] = []
            failed_requests: list[str] = []
            htmx_requests: list[str] = []

            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.on("requestfailed", lambda req: failed_requests.append(req.url))

            def track_htmx(req: Request) -> None:
                if req.headers.get("hx-request") == "true":
                    htmx_requests.append(req.url)

            page.on("request", track_htmx)

            response = page.goto(f"{BASE_URL}/", wait_until="networkidle")
            assert response is not None
            assert response.status == 200

            assert page.evaluate("typeof window.htmx === 'object'") is True
            assert page.get_by_test_id("product-card").count() == 6
            summary_text = page.get_by_test_id("catalog-results-summary").text_content() or ""
            assert "15 produtos encontrados" in summary_text
            assert "Página 1 de 3" in summary_text
            assert "Protótipo Legado Descontinuado" not in page.content()

            page.evaluate("window.__catalogMarker = 'same-document'")

            page.get_by_test_id("pagination-next").click()
            page.wait_for_function("window.location.search.includes('page=2')")
            page.wait_for_timeout(150)
            assert page.evaluate("window.__catalogMarker") == "same-document"
            assert any("page=2" in url for url in htmx_requests)
            assert "Página 2 de 3" in (
                page.get_by_test_id("catalog-results-summary").text_content() or ""
            )

            page.select_option("#filter-category", "perifericos")
            page.fill("#filter-min-price", "200")
            page.fill("#filter-max-price", "500")
            page.select_option("#filter-sort", "price_asc")
            page.get_by_test_id("apply-filters").click()
            page.wait_for_function("window.location.search.includes('category=perifericos')")
            page.wait_for_timeout(150)

            assert page.evaluate("window.__catalogMarker") == "same-document"
            filtered_cards = page.get_by_test_id("product-card")
            assert filtered_cards.count() == 3
            slugs = [
                filtered_cards.nth(index).get_attribute("data-product-slug")
                for index in range(3)
            ]
            assert slugs == [
                "suporte-articulado-monitor",
                "mouse-ergonomico-vertical",
                "teclado-mecanico-compacto",
            ]

            filtered_url = page.url
            reloaded = page.goto(filtered_url, wait_until="networkidle")
            assert reloaded is not None
            assert reloaded.status == 200
            assert page.get_by_test_id("product-card").count() == 3

            page.fill("#filter-min-price", "900")
            page.fill("#filter-max-price", "100")
            page.get_by_test_id("apply-filters").click()
            page.get_by_test_id("catalog-validation-error").wait_for(state="visible")
            assert "preço mínimo" in (
                page.get_by_test_id("catalog-validation-error").text_content() or ""
            ).lower()

            page.goto(f"{BASE_URL}/", wait_until="networkidle")
            page.fill("#filter-q", "produto-que-nao-existe")
            page.get_by_test_id("apply-filters").click()
            page.get_by_test_id("catalog-empty-state").wait_for(state="visible")

            page.fill("#filter-q", "Notebook")
            page.get_by_test_id("apply-filters").click()
            page.wait_for_function("window.location.search.includes('q=Notebook')")
            page.wait_for_timeout(150)
            search_cards = page.get_by_test_id("product-card")
            assert search_cards.count() == 2
            search_slugs = {
                search_cards.nth(index).get_attribute("data-product-slug")
                for index in range(2)
            }
            assert search_slugs == {"notebook-dev-14", "ssd-nvme-2tb-pcie4"}

            page.get_by_role("link", name="Notebook Dev 14").first.click()
            page.wait_for_url(f"{BASE_URL}/produtos/notebook-dev-14")
            assert page.get_by_test_id("product-detail-title").text_content() == "Notebook Dev 14"
            assert page.get_by_test_id("product-detail-price").text_content() == "R$ 6.499,00"
            assert "8 unidades disponíveis" in (
                page.get_by_test_id("product-detail-stock").text_content() or ""
            )

            main_img = page.get_by_test_id("product-gallery-main")
            assert main_img.get_attribute("src") == "/static/images/products/notebook-dev-14.svg"
            thumbs = page.get_by_test_id("product-gallery-thumb")
            assert thumbs.count() == 2
            thumbs.nth(1).click()
            page.wait_for_function(
                "document.querySelector('[data-testid=\"product-gallery-main\"]')"
                ".getAttribute('src').includes('notebook-dev-14-ports.svg')"
            )

            out_of_stock_resp = page.goto(
                f"{BASE_URL}/produtos/mini-servidor-lab-64gb",
                wait_until="networkidle",
            )
            assert out_of_stock_resp is not None
            assert out_of_stock_resp.status == 200
            assert "Produto esgotado" in (
                page.get_by_test_id("product-detail-stock").text_content() or ""
            )

            no_image_resp = page.goto(
                f"{BASE_URL}/produtos/deskpad-antiderrapante-grande",
                wait_until="networkidle",
            )
            assert no_image_resp is not None
            assert no_image_resp.status == 200
            assert page.get_by_test_id("product-placeholder").is_visible()

            inactive_resp = page.goto(
                f"{BASE_URL}/produtos/prototipo-legado-descontinuado",
                wait_until="networkidle",
            )
            assert inactive_resp is not None
            assert inactive_resp.status == 404
            assert page.get_by_test_id("not-found-panel").is_visible()

            metrics = context.request.get(f"{BASE_URL}/metrics")
            assert metrics.status == 200
            metrics_body = metrics.text()
            assert 'catalog_product_searches_total{outcome="hit"} ' in metrics_body
            assert 'catalog_product_searches_total{outcome="empty"} ' in metrics_body
            assert 'catalog_product_searches_total{outcome="hit"} 0' not in metrics_body
            assert 'catalog_product_searches_total{outcome="empty"} 0' not in metrics_body

            assert page_errors == []
            assert failed_requests == []
        finally:
            browser.close()
