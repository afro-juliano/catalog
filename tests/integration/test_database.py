import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from catalog.config import Settings
from catalog.db.models import Category, Product, ProductImage
from catalog.db.seed import (
    INITIAL_CATEGORIES,
    INITIAL_PRODUCT_IMAGES,
    INITIAL_PRODUCTS,
    seed_initial_data,
)
from catalog.db.session import Database
from catalog.main import create_app


def make_database() -> Database:
    return Database(os.environ["DATABASE_URL"])


def test_postgres_has_migrated_catalog_schema() -> None:
    database = make_database()
    try:
        with database.engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
            assert connection.execute(text("SELECT current_database()")).scalar_one() == "catalog"
            version = connection.execute(text("SHOW server_version")).scalar_one()
            assert version.startswith("17.12")
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            assert revision == "0002_add_product_images"
            tables = set(inspect(connection).get_table_names())
            assert {"categories", "products", "product_images", "alembic_version"} <= tables
            product_indexes = {idx["name"] for idx in inspect(connection).get_indexes("products")}
            assert {
                "ix_products_active_category_id",
                "ix_products_active_price_cents",
            } <= product_indexes
    finally:
        database.dispose()


def test_seed_is_idempotent_and_preserves_existing_records() -> None:
    database = make_database()
    try:
        with database.session_factory() as session:
            extra_category = Category(
                name="Acessórios Extras",
                slug="acessorios-extras-integracao",
                description="Registro pré-existente para provar preservação.",
            )
            session.add(extra_category)
            session.commit()

            first = seed_initial_data(session)
            second = seed_initial_data(session)

            assert first.categories_inserted == len(INITIAL_CATEGORIES)
            assert first.products_inserted == len(INITIAL_PRODUCTS)
            assert first.images_inserted == len(INITIAL_PRODUCT_IMAGES)
            assert second.categories_inserted == 0
            assert second.products_inserted == 0
            assert second.images_inserted == 0

            preserved = session.execute(
                select(Category).where(Category.slug == "acessorios-extras-integracao")
            ).scalar_one_or_none()
            assert preserved is not None
            session.delete(preserved)
            session.commit()
    finally:
        database.dispose()


def test_database_constraints_reject_negative_values_and_cascade_images() -> None:
    database = make_database()
    try:
        with database.session_factory() as session:
            seed_initial_data(session)
            category = session.execute(
                select(Category).where(Category.slug == "computadores")
            ).scalar_one()

            session.add(
                Product(
                    category_id=category.id,
                    name="Produto Inválido",
                    slug="produto-preco-negativo",
                    price_cents=-100,
                    stock_quantity=1,
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            session.add(
                Product(
                    category_id=category.id,
                    name="Produto Estoque Inválido",
                    slug="produto-estoque-negativo",
                    price_cents=100,
                    stock_quantity=-1,
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            temp_product = Product(
                category_id=category.id,
                name="Produto Temporário Imagem",
                slug="produto-temporario-imagem",
                price_cents=5000,
                stock_quantity=2,
            )
            session.add(temp_product)
            session.flush()

            session.add(
                ProductImage(
                    product_id=temp_product.id,
                    storage_key="static/images/products/notebook-dev-14.svg",
                    alt_text="Posição negativa",
                    position=-1,
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            temp_product = Product(
                category_id=category.id,
                name="Produto Temporário Cascade",
                slug="produto-temporario-cascade",
                price_cents=5000,
                stock_quantity=2,
            )
            session.add(temp_product)
            session.flush()
            session.add(
                ProductImage(
                    product_id=temp_product.id,
                    storage_key="static/images/products/notebook-dev-14.svg",
                    alt_text="Imagem válida",
                    position=0,
                    is_primary=True,
                )
            )
            session.commit()

            session.add(
                ProductImage(
                    product_id=temp_product.id,
                    storage_key="static/images/products/notebook-dev-14.svg",
                    alt_text="Duplicada",
                    position=1,
                    is_primary=False,
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            product_to_delete = session.execute(
                select(Product).where(Product.slug == "produto-temporario-cascade")
            ).scalar_one()
            deleted_id = product_to_delete.id
            session.delete(product_to_delete)
            session.commit()

            remaining_images = (
                session.execute(select(ProductImage).where(ProductImage.product_id == deleted_id))
                .scalars()
                .all()
            )
            assert remaining_images == []
    finally:
        database.dispose()


def test_public_catalog_api_and_web_work_against_real_postgres() -> None:
    database = make_database()
    try:
        with database.session_factory() as session:
            seed_initial_data(session)
        settings = Settings(
            APP_ENV="integration",
            APP_VERSION="0.1.0",
            LOG_LEVEL="INFO",
            DATABASE_URL=os.environ["DATABASE_URL"],
        )
        application = create_app(settings=settings, database=database)
        with TestClient(application) as client:
            ready = client.get("/health/ready")
            status_response = client.get("/api/v1/status")
            categories_response = client.get("/api/v1/categories")
            page_one = client.get("/api/v1/products?page=1&page_size=6&sort=name_asc")
            page_three = client.get("/api/v1/products?page=3&page_size=6&sort=name_asc")
            filtered = client.get(
                "/api/v1/products?category=perifericos&min_price_cents=20000"
                "&max_price_cents=50000&sort=price_asc"
            )
            searched = client.get("/api/v1/products?q=nvme")
            literal_wildcard = client.get("/api/v1/products?q=%25")
            detail_multi = client.get("/api/v1/products/notebook-dev-14")
            detail_no_image = client.get("/api/v1/products/deskpad-antiderrapante-grande")
            detail_inactive = client.get("/api/v1/products/prototipo-legado-descontinuado")
            home = client.get("/")
            htmx_home = client.get("/?category=audio-e-video", headers={"HX-Request": "true"})
            detail_html = client.get("/produtos/notebook-dev-14")
            inactive_html = client.get("/produtos/prototipo-legado-descontinuado")
            metrics = client.get("/metrics")

        assert ready.status_code == 200
        assert ready.json() == {"status": "ready", "database": "ok"}

        assert status_response.status_code == 200
        body = status_response.json()
        assert body["categories_count"] == len(INITIAL_CATEGORIES)
        assert body["products_count"] == len(INITIAL_PRODUCTS)

        assert categories_response.status_code == 200
        categories_map = {
            item["slug"]: item["active_products_count"]
            for item in categories_response.json()["items"]
        }
        assert categories_map == {
            "armazenamento-e-rede": 3,
            "audio-e-video": 3,
            "computadores": 4,
            "perifericos": 5,
        }

        assert page_one.status_code == 200
        page_one_data = page_one.json()
        assert page_one_data["pagination"] == {
            "page": 1,
            "page_size": 6,
            "total_items": 15,
            "total_pages": 3,
            "has_previous": False,
            "has_next": True,
        }
        assert len(page_one_data["items"]) == 6
        assert all(
            item["slug"] != "prototipo-legado-descontinuado" for item in page_one_data["items"]
        )

        assert page_three.status_code == 200
        assert len(page_three.json()["items"]) == 3
        assert page_three.json()["pagination"]["has_next"] is False

        assert filtered.status_code == 200
        assert [item["slug"] for item in filtered.json()["items"]] == [
            "suporte-articulado-monitor",
            "mouse-ergonomico-vertical",
            "teclado-mecanico-compacto",
        ]

        assert searched.status_code == 200
        assert {item["slug"] for item in searched.json()["items"]} == {
            "notebook-dev-14",
            "ssd-nvme-2tb-pcie4",
        }

        assert literal_wildcard.status_code == 200
        assert {item["slug"] for item in literal_wildcard.json()["items"]} == {
            "teclado-mecanico-compacto",
        }

        assert detail_multi.status_code == 200
        assert len(detail_multi.json()["images"]) == 2
        assert detail_multi.json()["images"][0]["is_primary"] is True

        assert detail_no_image.status_code == 200
        assert detail_no_image.json()["images"] == []

        assert detail_inactive.status_code == 404

        assert home.status_code == 200
        assert "Catálogo de Produtos" in home.text
        assert "Protótipo Legado Descontinuado" not in home.text

        assert htmx_home.status_code == 200
        assert "<!DOCTYPE html>" not in htmx_home.text
        assert "Headset ANC Profissional" in htmx_home.text

        assert detail_html.status_code == 200
        assert "Notebook Dev 14" in detail_html.text
        assert inactive_html.status_code == 404

        assert metrics.status_code == 200
        assert "catalog_http_requests_total" in metrics.text
        assert 'catalog_product_searches_total{outcome="hit"} 2' in metrics.text
    finally:
        database.dispose()
