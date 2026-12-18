from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from catalog.config import get_settings
from catalog.db.models import Category, Product
from catalog.db.session import Database


@dataclass(frozen=True)
class SeedResult:
    categories_inserted: int
    products_inserted: int


INITIAL_CATEGORIES: tuple[dict[str, str], ...] = (
    {
        "name": "Computadores",
        "slug": "computadores",
        "description": "Equipamentos e acessórios para trabalho e desenvolvimento.",
    },
    {
        "name": "Periféricos",
        "slug": "perifericos",
        "description": "Teclados, mouses e dispositivos de entrada e saída.",
    },
)

INITIAL_PRODUCTS: tuple[dict[str, object], ...] = (
    {
        "category_slug": "computadores",
        "name": "Notebook Dev 14",
        "slug": "notebook-dev-14",
        "description": "Notebook compacto com 32 GB de memória e SSD NVMe.",
        "price_cents": 649900,
        "stock_quantity": 8,
        "active": True,
    },
    {
        "category_slug": "perifericos",
        "name": "Teclado Mecânico Compacto",
        "slug": "teclado-mecanico-compacto",
        "description": "Teclado mecânico ABNT2 com switches táteis.",
        "price_cents": 42900,
        "stock_quantity": 25,
        "active": True,
    },
    {
        "category_slug": "perifericos",
        "name": "Monitor IPS 27",
        "slug": "monitor-ips-27",
        "description": "Monitor QHD de 27 polegadas com ajuste de altura.",
        "price_cents": 189900,
        "stock_quantity": 12,
        "active": True,
    },
)


def seed_initial_data(session: Session) -> SeedResult:
    categories_inserted = 0
    for item in INITIAL_CATEGORIES:
        statement = (
            pg_insert(Category)
            .values(
                name=item["name"],
                slug=item["slug"],
                description=item["description"],
            )
            .on_conflict_do_nothing(index_elements=["slug"])
            .returning(Category.id)
        )
        inserted_id = session.execute(statement).scalar_one_or_none()
        if inserted_id is not None:
            categories_inserted += 1

    categories_by_slug = {
        slug: category_id
        for category_id, slug in session.execute(select(Category.id, Category.slug)).all()
    }

    products_inserted = 0
    for product in INITIAL_PRODUCTS:
        category_slug = str(product["category_slug"])
        category_id = categories_by_slug[category_slug]
        product_statement = (
            pg_insert(Product)
            .values(
                category_id=category_id,
                name=product["name"],
                slug=product["slug"],
                description=product["description"],
                price_cents=product["price_cents"],
                stock_quantity=product["stock_quantity"],
                active=product["active"],
            )
            .on_conflict_do_nothing(index_elements=["slug"])
            .returning(Product.id)
        )
        inserted_product_id = session.execute(product_statement).scalar_one_or_none()
        if inserted_product_id is not None:
            products_inserted += 1

    session.commit()
    return SeedResult(
        categories_inserted=categories_inserted,
        products_inserted=products_inserted,
    )


def main() -> None:
    settings = get_settings()
    database = Database(settings.database_url)
    try:
        with database.session_factory() as session:
            result = seed_initial_data(session)
        print(
            f"Seed concluído: {result.categories_inserted} categorias inseridas, "
            f"{result.products_inserted} produtos inseridos."
        )
    finally:
        database.dispose()


if __name__ == "__main__":
    main()
