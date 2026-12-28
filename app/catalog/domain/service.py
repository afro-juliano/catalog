from typing import Protocol

from catalog.domain.models import (
    CategorySummary,
    ImageUrlResolver,
    LocalStaticImageUrlResolver,
    PaginatedProducts,
    PaginationMeta,
    ProductDetail,
    ProductFilter,
    ProductImageRecord,
    ProductImageView,
    ProductRecord,
    ProductSummary,
    format_brl,
)


class SearchMetricsObserver(Protocol):
    def observe_search(self, *, has_results: bool) -> None: ...


class CatalogRepository(Protocol):
    def list_categories(self) -> list[CategorySummary]: ...
    def list_active_products(self, filters: ProductFilter) -> tuple[list[ProductRecord], int]: ...
    def get_active_product_by_slug(self, slug: str) -> ProductRecord | None: ...


class CatalogService:
    def __init__(
        self,
        *,
        repository: CatalogRepository,
        image_resolver: ImageUrlResolver | None = None,
        metrics: SearchMetricsObserver | None = None,
    ) -> None:
        self._repository = repository
        self._image_resolver: ImageUrlResolver = image_resolver or LocalStaticImageUrlResolver()
        self._metrics = metrics

    def list_categories(self) -> list[CategorySummary]:
        return self._repository.list_categories()

    def list_products(self, filters: ProductFilter) -> PaginatedProducts:
        records, total_items = self._repository.list_active_products(filters)
        if filters.q is not None and self._metrics is not None:
            self._metrics.observe_search(has_results=total_items > 0)
        items = tuple(self._to_summary(record) for record in records if record.active)
        pagination = PaginationMeta.build(
            page=filters.page,
            page_size=filters.page_size,
            total_items=total_items,
        )
        return PaginatedProducts(items=items, pagination=pagination, filters=filters)

    def get_product_detail(self, slug: str) -> ProductDetail | None:
        cleaned_slug = slug.strip().lower()
        if not cleaned_slug:
            return None
        record = self._repository.get_active_product_by_slug(cleaned_slug)
        if record is None or not record.active:
            return None
        return ProductDetail(
            id=record.id,
            slug=record.slug,
            name=record.name,
            description=record.description,
            price_cents=record.price_cents,
            price_formatted=format_brl(record.price_cents),
            stock_quantity=record.stock_quantity,
            in_stock=record.stock_quantity > 0,
            category=record.category,
            images=self._resolve_images(record.images, fallback_alt=record.name),
        )

    def _to_summary(self, record: ProductRecord) -> ProductSummary:
        images = self._resolve_images(record.images, fallback_alt=record.name)
        return ProductSummary(
            id=record.id,
            slug=record.slug,
            name=record.name,
            description=record.description,
            price_cents=record.price_cents,
            price_formatted=format_brl(record.price_cents),
            stock_quantity=record.stock_quantity,
            in_stock=record.stock_quantity > 0,
            category=record.category,
            primary_image=images[0] if images else None,
        )

    def _resolve_images(
        self,
        records: tuple[ProductImageRecord, ...],
        *,
        fallback_alt: str,
    ) -> tuple[ProductImageView, ...]:
        ordered = sorted(
            records,
            key=lambda image: (not image.is_primary, image.position, image.id),
        )
        resolved: list[ProductImageView] = []
        for image in ordered:
            url = self._image_resolver.resolve(image.storage_key)
            if url is None:
                continue
            resolved.append(
                ProductImageView(
                    id=image.id,
                    url=url,
                    alt_text=image.alt_text.strip() or fallback_alt,
                    position=image.position,
                    is_primary=image.is_primary,
                )
            )
        return tuple(resolved)
