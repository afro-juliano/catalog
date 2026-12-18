from dataclasses import dataclass

from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from catalog.db.models import Category, Product


@dataclass(frozen=True)
class CatalogCounts:
    categories: int
    products: int


class Database:
    def __init__(self, database_url: str) -> None:
        self.engine: Engine = create_engine(database_url, pool_pre_ping=True)
        self.session_factory: sessionmaker[Session] = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
        )

    def check_health(self) -> bool:
        try:
            with self.engine.connect() as connection:
                return bool(connection.execute(text("SELECT 1")).scalar_one() == 1)
        except SQLAlchemyError:
            return False

    def get_counts(self) -> CatalogCounts:
        with self.session_factory() as session:
            categories_count = session.execute(select(func.count(Category.id))).scalar_one()
            products_count = session.execute(select(func.count(Product.id))).scalar_one()
            return CatalogCounts(
                categories=int(categories_count),
                products=int(products_count),
            )

    def dispose(self) -> None:
        self.engine.dispose()
