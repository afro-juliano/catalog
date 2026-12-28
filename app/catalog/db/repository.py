from sqlalchemy import ColumnElement, Select, and_, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload, sessionmaker

from catalog.db.models import Category, Product
from catalog.domain.models import (
    CategoryRef,
    CategorySummary,
    ProductFilter,
    ProductImageRecord,
    ProductRecord,
)


def _escape_like_term(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _to_product_record(product: Product) -> ProductRecord:
    return ProductRecord(
        id=product.id,
        slug=product.slug,
        name=product.name,
        description=product.description,
        price_cents=product.price_cents,
        stock_quantity=product.stock_quantity,
        active=product.active,
        category=CategoryRef(
            id=product.category.id,
            name=product.category.name,
            slug=product.category.slug,
            description=product.category.description,
        ),
        images=tuple(
            ProductImageRecord(
                id=image.id,
                storage_key=image.storage_key,
                alt_text=image.alt_text,
                position=image.position,
                is_primary=image.is_primary,
            )
            for image in product.images
        ),
    )


class SqlAlchemyCatalogRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def list_categories(self) -> list[CategorySummary]:
        statement = (
            select(
                Category.id,
                Category.name,
                Category.slug,
                Category.description,
                func.count(Product.id).label("active_products_count"),
            )
            .outerjoin(
                Product,
                and_(Product.category_id == Category.id, Product.active.is_(True)),
            )
            .group_by(Category.id)
            .order_by(func.lower(Category.name).asc(), Category.id.asc())
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return [
            CategorySummary(
                id=int(row.id),
                name=str(row.name),
                slug=str(row.slug),
                description=row.description,
                active_products_count=int(row.active_products_count),
            )
            for row in rows
        ]

    def list_active_products(self, filters: ProductFilter) -> tuple[list[ProductRecord], int]:
        conditions = self._build_conditions(filters)
        count_stmt = (
            select(func.count(Product.id))
            .select_from(Product)
            .join(Category, Product.category_id == Category.id)
            .where(*conditions)
        )
        items_stmt = (
            select(Product)
            .join(Category, Product.category_id == Category.id)
            .options(joinedload(Product.category), selectinload(Product.images))
            .where(*conditions)
        )
        items_stmt = self._apply_sort(items_stmt, filters)
        offset = (filters.page - 1) * filters.page_size
        items_stmt = items_stmt.offset(offset).limit(filters.page_size)

        with self._session_factory() as session:
            total_items = int(session.execute(count_stmt).scalar_one())
            products = list(session.execute(items_stmt).scalars().unique().all())
        return ([_to_product_record(product) for product in products], total_items)

    def get_active_product_by_slug(self, slug: str) -> ProductRecord | None:
        statement = (
            select(Product)
            .options(joinedload(Product.category), selectinload(Product.images))
            .where(func.lower(Product.slug) == slug.lower(), Product.active.is_(True))
        )
        with self._session_factory() as session:
            product = session.execute(statement).scalars().unique().one_or_none()
        if product is None:
            return None
        return _to_product_record(product)

    def _build_conditions(self, filters: ProductFilter) -> list[ColumnElement[bool]]:
        conditions: list[ColumnElement[bool]] = [Product.active.is_(True)]
        if filters.category is not None:
            conditions.append(func.lower(Category.slug) == filters.category.lower())
        if filters.min_price_cents is not None:
            conditions.append(Product.price_cents >= filters.min_price_cents)
        if filters.max_price_cents is not None:
            conditions.append(Product.price_cents <= filters.max_price_cents)
        if filters.q is not None:
            pattern = f"%{_escape_like_term(filters.q)}%"
            conditions.append(
                or_(
                    Product.name.ilike(pattern, escape="\\"),
                    Product.description.ilike(pattern, escape="\\"),
                    Category.name.ilike(pattern, escape="\\"),
                )
            )
        return conditions

    def _apply_sort(
        self,
        statement: Select[tuple[Product]],
        filters: ProductFilter,
    ) -> Select[tuple[Product]]:
        if filters.sort == "price_asc":
            return statement.order_by(Product.price_cents.asc(), Product.id.asc())
        if filters.sort == "price_desc":
            return statement.order_by(Product.price_cents.desc(), Product.id.asc())
        if filters.sort == "newest":
            return statement.order_by(Product.created_at.desc(), Product.id.desc())
        return statement.order_by(func.lower(Product.name).asc(), Product.id.asc())
