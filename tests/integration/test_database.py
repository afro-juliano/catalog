import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from catalog.config import Settings
from catalog.db.models import Category, Product
from catalog.db.seed import INITIAL_CATEGORIES, INITIAL_PRODUCTS, seed_initial_data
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
            assert revision == "0001_initial_catalog_schema"
            tables = set(inspect(connection).get_table_names())
            assert {"categories", "products", "alembic_version"} <= tables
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
            assert second.categories_inserted == 0
            assert second.products_inserted == 0

            preserved = session.execute(
                select(Category).where(Category.slug == "acessorios-extras-integracao")
            ).scalar_one_or_none()
            assert preserved is not None
            session.delete(preserved)
            session.commit()
    finally:
        database.dispose()


def test_database_constraints_reject_negative_price_and_stock() -> None:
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
    finally:
        database.dispose()


def test_app_endpoints_work_against_real_postgres() -> None:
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
            home = client.get("/")
            metrics = client.get("/metrics")

        assert ready.status_code == 200
        assert ready.json() == {"status": "ready", "database": "ok"}
        assert status_response.status_code == 200
        body = status_response.json()
        assert body["categories_count"] == len(INITIAL_CATEGORIES)
        assert body["products_count"] == len(INITIAL_PRODUCTS)
        assert home.status_code == 200
        assert "Catálogo de Produtos" in home.text
        assert metrics.status_code == 200
        assert "catalog_http_requests_total" in metrics.text
    finally:
        database.dispose()
