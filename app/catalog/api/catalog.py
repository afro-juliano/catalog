from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from catalog.domain import (
    DEFAULT_PAGE,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    MAX_PRICE_CENTS,
    MAX_SEARCH_QUERY_LENGTH,
    CatalogService,
    CatalogValidationError,
    CategoryRef,
    ProductDetail,
    ProductFilter,
    ProductImageView,
    ProductSummary,
    SortOrder,
    normalize_category_slug,
    normalize_search_query,
)

router = APIRouter(prefix="/api/v1", tags=["catalog"])


class CategoryRefSchema(BaseModel):
    id: int
    name: str
    slug: str
    description: str | None = None


class CategorySummarySchema(BaseModel):
    id: int
    name: str
    slug: str
    description: str | None = None
    active_products_count: int


class CategoryListResponse(BaseModel):
    items: list[CategorySummarySchema]


class ProductImageSchema(BaseModel):
    id: int
    url: str
    alt_text: str
    position: int
    is_primary: bool


class ProductSummarySchema(BaseModel):
    id: int
    slug: str
    name: str
    description: str | None = None
    price_cents: int
    price_formatted: str
    stock_quantity: int
    in_stock: bool
    category: CategoryRefSchema
    primary_image: ProductImageSchema | None = None


class ProductDetailSchema(BaseModel):
    id: int
    slug: str
    name: str
    description: str | None = None
    price_cents: int
    price_formatted: str
    stock_quantity: int
    in_stock: bool
    category: CategoryRefSchema
    images: list[ProductImageSchema]


class PaginationSchema(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_previous: bool
    has_next: bool


class ActiveFiltersSchema(BaseModel):
    q: str | None = None
    category: str | None = None
    min_price_cents: int | None = None
    max_price_cents: int | None = None
    sort: SortOrder


class ProductListResponse(BaseModel):
    items: list[ProductSummarySchema]
    pagination: PaginationSchema
    filters: ActiveFiltersSchema


def _map_category_ref(category: CategoryRef) -> CategoryRefSchema:
    return CategoryRefSchema(
        id=category.id,
        name=category.name,
        slug=category.slug,
        description=category.description,
    )


def _map_image(image: ProductImageView) -> ProductImageSchema:
    return ProductImageSchema(
        id=image.id,
        url=image.url,
        alt_text=image.alt_text,
        position=image.position,
        is_primary=image.is_primary,
    )


def _map_product_summary(product: ProductSummary) -> ProductSummarySchema:
    return ProductSummarySchema(
        id=product.id,
        slug=product.slug,
        name=product.name,
        description=product.description,
        price_cents=product.price_cents,
        price_formatted=product.price_formatted,
        stock_quantity=product.stock_quantity,
        in_stock=product.in_stock,
        category=_map_category_ref(product.category),
        primary_image=_map_image(product.primary_image) if product.primary_image else None,
    )


def _map_product_detail(product: ProductDetail) -> ProductDetailSchema:
    return ProductDetailSchema(
        id=product.id,
        slug=product.slug,
        name=product.name,
        description=product.description,
        price_cents=product.price_cents,
        price_formatted=product.price_formatted,
        stock_quantity=product.stock_quantity,
        in_stock=product.in_stock,
        category=_map_category_ref(product.category),
        images=[_map_image(image) for image in product.images],
    )


@router.get("/categories", response_model=CategoryListResponse)
def list_categories(request: Request) -> CategoryListResponse:
    service: CatalogService = request.app.state.catalog_service
    try:
        categories = service.list_categories()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable.",
        ) from error
    return CategoryListResponse(
        items=[
            CategorySummarySchema(
                id=category.id,
                name=category.name,
                slug=category.slug,
                description=category.description,
                active_products_count=category.active_products_count,
            )
            for category in categories
        ]
    )


@router.get("/products", response_model=ProductListResponse)
def list_products(
    request: Request,
    q: Annotated[str | None, Query(max_length=MAX_SEARCH_QUERY_LENGTH)] = None,
    category: Annotated[str | None, Query(max_length=120)] = None,
    min_price_cents: Annotated[int | None, Query(ge=0, le=MAX_PRICE_CENTS)] = None,
    max_price_cents: Annotated[int | None, Query(ge=0, le=MAX_PRICE_CENTS)] = None,
    sort: Annotated[SortOrder, Query()] = "name_asc",
    page: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> ProductListResponse:
    service: CatalogService = request.app.state.catalog_service
    try:
        product_filter = ProductFilter(
            q=normalize_search_query(q),
            category=normalize_category_slug(category),
            min_price_cents=min_price_cents,
            max_price_cents=max_price_cents,
            sort=sort,
            page=page,
            page_size=page_size,
        )
    except CatalogValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=error.message,
        ) from error

    try:
        result = service.list_products(product_filter)
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable.",
        ) from error

    return ProductListResponse(
        items=[_map_product_summary(item) for item in result.items],
        pagination=PaginationSchema(
            page=result.pagination.page,
            page_size=result.pagination.page_size,
            total_items=result.pagination.total_items,
            total_pages=result.pagination.total_pages,
            has_previous=result.pagination.has_previous,
            has_next=result.pagination.has_next,
        ),
        filters=ActiveFiltersSchema(
            q=result.filters.q,
            category=result.filters.category,
            min_price_cents=result.filters.min_price_cents,
            max_price_cents=result.filters.max_price_cents,
            sort=result.filters.sort,
        ),
    )


@router.get("/products/{slug}", response_model=ProductDetailSchema)
def get_product_detail(slug: str, request: Request) -> ProductDetailSchema:
    service: CatalogService = request.app.state.catalog_service
    try:
        detail = service.get_product_detail(slug)
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable.",
        ) from error
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found.",
        )
    return _map_product_detail(detail)
