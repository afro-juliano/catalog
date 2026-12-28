import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from catalog.config import Settings
from catalog.db.session import CatalogCounts
from catalog.domain import (
    CatalogService,
    CatalogValidationError,
    CategoryRef,
    CategorySummary,
    LocalStaticImageUrlResolver,
    PaginationMeta,
    ProductFilter,
    ProductImageRecord,
    ProductRecord,
    format_brl,
    parse_brl_to_cents,
)
from catalog.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[2]
HTMX_PATH = REPO_ROOT / "app" / "catalog" / "web" / "static" / "vendor" / "htmx-2.0.4.min.js"
HTMX_EXPECTED_SHA256 = "e209dda5c8235479f3166defc7750e1dbcd5a5c1808b7792fc2e6733768fb447"
TEMPLATES_DIR = REPO_ROOT / "app" / "catalog" / "web" / "templates"


class StubDatabase:
    def check_health(self) -> bool:
        return True

    def get_counts(self) -> CatalogCounts:
        return CatalogCounts(categories=2, products=4)

    def dispose(self) -> None:
        return None


class InMemoryCatalogRepository:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.categories = [
            CategoryRef(id=1, name="Computadores", slug="computadores", description="Notebooks"),
            CategoryRef(id=2, name="Periféricos", slug="perifericos", description="Teclados"),
        ]
        self.products = [
            ProductRecord(
                id=1,
                slug="notebook-dev-14",
                name="Notebook Dev 14",
                description="Notebook compacto com SSD NVMe.",
                price_cents=649900,
                stock_quantity=8,
                active=True,
                category=self.categories[0],
                images=(
                    ProductImageRecord(
                        id=12,
                        storage_key="static/images/products/notebook-dev-14-ports.svg",
                        alt_text="Portas laterais",
                        position=1,
                        is_primary=False,
                    ),
                    ProductImageRecord(
                        id=11,
                        storage_key="static/images/products/notebook-dev-14.svg",
                        alt_text="Vista frontal",
                        position=0,
                        is_primary=True,
                    ),
                    ProductImageRecord(
                        id=13,
                        storage_key="https://evil.example/img.png",
                        alt_text="Externa insegura",
                        position=2,
                        is_primary=False,
                    ),
                ),
            ),
            ProductRecord(
                id=2,
                slug="teclado-mecanico",
                name="Teclado Mecânico",
                description="Switches táteis ABNT2.",
                price_cents=42900,
                stock_quantity=0,
                active=True,
                category=self.categories[1],
                images=(),
            ),
            ProductRecord(
                id=3,
                slug="monitor-ips-27",
                name="Monitor IPS 27",
                description="Painel QHD para produtividade.",
                price_cents=189900,
                stock_quantity=12,
                active=True,
                category=self.categories[1],
                images=(
                    ProductImageRecord(
                        id=21,
                        storage_key="static/images/products/monitor-ips-27.svg",
                        alt_text="",
                        position=0,
                        is_primary=True,
                    ),
                ),
            ),
            ProductRecord(
                id=4,
                slug="item-inativo",
                name="Item Inativo",
                description="Não deve aparecer.",
                price_cents=10000,
                stock_quantity=5,
                active=False,
                category=self.categories[0],
                images=(),
            ),
        ]

    def list_categories(self) -> list[CategorySummary]:
        if self.fail:
            raise OperationalError("SELECT", {}, Exception("db down"))
        summaries: list[CategorySummary] = []
        for cat in sorted(self.categories, key=lambda item: item.name.lower()):
            active_count = sum(
                1 for prod in self.products if prod.active and prod.category.id == cat.id
            )
            summaries.append(
                CategorySummary(
                    id=cat.id,
                    name=cat.name,
                    slug=cat.slug,
                    description=cat.description,
                    active_products_count=active_count,
                )
            )
        return summaries

    def list_active_products(self, filters: ProductFilter) -> tuple[list[ProductRecord], int]:
        if self.fail:
            raise OperationalError("SELECT", {}, Exception("db down"))
        filtered = [prod for prod in self.products if prod.active]
        if filters.category is not None:
            filtered = [
                prod for prod in filtered if prod.category.slug.lower() == filters.category
            ]
        if filters.min_price_cents is not None:
            filtered = [prod for prod in filtered if prod.price_cents >= filters.min_price_cents]
        if filters.max_price_cents is not None:
            filtered = [prod for prod in filtered if prod.price_cents <= filters.max_price_cents]
        if filters.q is not None:
            needle = filters.q.lower()
            filtered = [
                prod
                for prod in filtered
                if needle in prod.name.lower()
                or needle in (prod.description or "").lower()
                or needle in prod.category.name.lower()
            ]
        if filters.sort == "price_asc":
            filtered.sort(key=lambda prod: (prod.price_cents, prod.id))
        elif filters.sort == "price_desc":
            filtered.sort(key=lambda prod: (-prod.price_cents, prod.id))
        elif filters.sort == "newest":
            filtered.sort(key=lambda prod: -prod.id)
        else:
            filtered.sort(key=lambda prod: (prod.name.lower(), prod.id))

        total = len(filtered)
        start = (filters.page - 1) * filters.page_size
        end = start + filters.page_size
        return (filtered[start:end], total)

    def get_active_product_by_slug(self, slug: str) -> ProductRecord | None:
        if self.fail:
            raise OperationalError("SELECT", {}, Exception("db down"))
        for prod in self.products:
            if prod.active and prod.slug.lower() == slug.lower():
                return prod
        return None


def make_catalog_client(*, fail: bool = False) -> TestClient:
    settings = Settings(APP_ENV="test", APP_VERSION="0.1.0", LOG_LEVEL="INFO")
    application = create_app(
        settings=settings,
        database=StubDatabase(),
        catalog_repository=InMemoryCatalogRepository(fail=fail),
    )
    return TestClient(application)


def test_format_brl_and_parse_brl_to_cents() -> None:
    assert format_brl(0) == "R$ 0,00"
    assert format_brl(99) == "R$ 0,99"
    assert format_brl(42900) == "R$ 429,00"
    assert format_brl(649900) == "R$ 6.499,00"

    assert parse_brl_to_cents(None, field="min_price") is None
    assert parse_brl_to_cents("   ", field="min_price") is None
    assert parse_brl_to_cents("500", field="min_price") == 50000
    assert parse_brl_to_cents("429,90", field="min_price") == 42990
    assert parse_brl_to_cents("429.90", field="min_price") == 42990
    assert parse_brl_to_cents("1.299,50", field="min_price") == 129950
    assert parse_brl_to_cents("R$ 89,9", field="min_price") == 8990

    for invalid in ("-10", "abc", "10,123", "10.123", "10,1,1", "99999999999"):
        with pytest.raises(CatalogValidationError):
            parse_brl_to_cents(invalid, field="min_price")


def test_local_static_image_resolver_rejects_unsafe_keys() -> None:
    resolver = LocalStaticImageUrlResolver()
    assert resolver.resolve("static/images/products/notebook-dev-14.svg") == (
        "/static/images/products/notebook-dev-14.svg"
    )
    for unsafe in (
        "https://example.com/img.png",
        "http://example.com/img.png",
        "javascript:alert(1)",
        "static/../secret.txt",
        "static/images\\evil.svg",
        "products/s3-key.png",
        "static/images/file.svg?foo=1",
        "static/",
    ):
        assert resolver.resolve(unsafe) is None


def test_product_filter_and_pagination_validation() -> None:
    with pytest.raises(CatalogValidationError):
        ProductFilter(min_price_cents=5000, max_price_cents=1000)
    with pytest.raises(CatalogValidationError):
        ProductFilter(page=0)
    with pytest.raises(CatalogValidationError):
        ProductFilter(page_size=51)
    with pytest.raises(CatalogValidationError):
        ProductFilter(q="a" * 101)

    empty_meta = PaginationMeta.build(page=1, page_size=6, total_items=0)
    assert empty_meta.total_pages == 0
    assert empty_meta.has_previous is False
    assert empty_meta.has_next is False

    page_two = PaginationMeta.build(page=2, page_size=6, total_items=15)
    assert page_two.total_pages == 3
    assert page_two.has_previous is True
    assert page_two.has_next is True


def test_catalog_service_orders_images_filters_unsafe_urls_and_tracks_searches() -> None:
    outcomes: list[bool] = []

    class SpyMetrics:
        def observe_search(self, *, has_results: bool) -> None:
            outcomes.append(has_results)

    service = CatalogService(
        repository=InMemoryCatalogRepository(),
        metrics=SpyMetrics(),
    )
    detail = service.get_product_detail("notebook-dev-14")
    assert detail is not None
    assert [image.id for image in detail.images] == [11, 12]
    assert service.get_product_detail("item-inativo") is None

    service.list_products(ProductFilter())
    assert outcomes == []

    hit_result = service.list_products(ProductFilter(q="notebook"))
    assert hit_result.pagination.total_items == 1
    empty_result = service.list_products(ProductFilter(q="inexistente"))
    assert empty_result.pagination.total_items == 0
    assert outcomes == [True, False]


def test_api_catalog_endpoints_contracts_and_metrics() -> None:
    with make_catalog_client() as client:
        categories = client.get("/api/v1/categories")
        assert categories.status_code == 200
        assert len(categories.json()["items"]) == 2
        assert categories.json()["items"][0]["slug"] == "computadores"
        assert categories.json()["items"][0]["active_products_count"] == 1

        products = client.get("/api/v1/products?page=1&page_size=2&sort=price_asc")
        assert products.status_code == 200
        payload = products.json()
        assert payload["pagination"] == {
            "page": 1,
            "page_size": 2,
            "total_items": 3,
            "total_pages": 2,
            "has_previous": False,
            "has_next": True,
        }
        assert [item["slug"] for item in payload["items"]] == [
            "teclado-mecanico",
            "monitor-ips-27",
        ]
        assert payload["items"][0]["in_stock"] is False
        assert payload["items"][0]["primary_image"] is None
        assert payload["items"][1]["primary_image"]["alt_text"] == "Monitor IPS 27"

        detail = client.get("/api/v1/products/notebook-dev-14")
        assert detail.status_code == 200
        assert len(detail.json()["images"]) == 2

        inactive = client.get("/api/v1/products/item-inativo")
        assert inactive.status_code == 404

        invalid_range = client.get("/api/v1/products?min_price_cents=5000&max_price_cents=1000")
        assert invalid_range.status_code == 422

        client.get("/api/v1/products?q=teclado")
        client.get("/api/v1/products?q=nao-existe")
        metrics = client.get("/metrics")
        assert 'catalog_product_searches_total{outcome="hit"} 1' in metrics.text
        assert 'catalog_product_searches_total{outcome="empty"} 1' in metrics.text

        openapi = client.get("/openapi.json")
        paths = openapi.json()["paths"]
        assert "/api/v1/categories" in paths
        assert "/api/v1/products" in paths
        assert "/api/v1/products/{slug}" in paths


def test_web_routes_support_full_html_htmx_fragments_validation_and_404() -> None:
    with make_catalog_client() as client:
        full_page = client.get("/")
        assert full_page.status_code == 200
        assert full_page.headers["vary"] == "HX-Request"
        assert "<!DOCTYPE html>" in full_page.text
        assert "Notebook Dev 14" in full_page.text
        assert "Item Inativo" not in full_page.text

        htmx_fragment = client.get(
            "/?category=perifericos&sort=price_desc",
            headers={"HX-Request": "true"},
        )
        assert htmx_fragment.status_code == 200
        assert htmx_fragment.headers["vary"] == "HX-Request"
        assert "<!DOCTYPE html>" not in htmx_fragment.text
        assert "Monitor IPS 27" in htmx_fragment.text
        assert "Notebook Dev 14" not in htmx_fragment.text

        invalid_web = client.get("/?min_price=1000&max_price=100", headers={"HX-Request": "true"})
        assert invalid_web.status_code == 422
        assert 'data-testid="catalog-validation-error"' in invalid_web.text

        detail_page = client.get("/produtos/notebook-dev-14")
        assert detail_page.status_code == 200
        assert "R$ 6.499,00" in detail_page.text
        assert "/static/images/products/notebook-dev-14.svg" in detail_page.text

        gallery_fragment = client.get(
            "/produtos/notebook-dev-14?image=12",
            headers={"HX-Request": "true", "HX-Target": "product-gallery"},
        )
        assert gallery_fragment.status_code == 200
        assert "<!DOCTYPE html>" not in gallery_fragment.text
        assert "/static/images/products/notebook-dev-14-ports.svg" in gallery_fragment.text

        missing_page = client.get("/produtos/item-inativo")
        assert missing_page.status_code == 404
        assert 'data-testid="not-found-panel"' in missing_page.text


def test_catalog_endpoints_return_503_when_database_fails() -> None:
    with make_catalog_client(fail=True) as client:
        assert client.get("/api/v1/categories").status_code == 503
        assert client.get("/api/v1/products").status_code == 503
        assert client.get("/api/v1/products/notebook-dev-14").status_code == 503
        assert client.get("/").status_code == 503
        assert client.get("/produtos/notebook-dev-14").status_code == 503


def test_htmx_asset_checksum_and_offline_templates() -> None:
    assert HTMX_PATH.is_file()
    digest = hashlib.sha256(HTMX_PATH.read_bytes()).hexdigest()
    assert digest == HTMX_EXPECTED_SHA256

    for template_path in sorted(TEMPLATES_DIR.glob("*.html")):
        content = template_path.read_text(encoding="utf-8")
        assert "http://" not in content
        assert "https://" not in content
