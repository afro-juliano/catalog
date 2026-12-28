import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal, Protocol

SortOrder = Literal["name_asc", "price_asc", "price_desc", "newest"]

ALLOWED_SORT_ORDERS: tuple[SortOrder, ...] = (
    "name_asc",
    "price_asc",
    "price_desc",
    "newest",
)
DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 6
MAX_PAGE_SIZE = 50
MAX_SEARCH_QUERY_LENGTH = 100
MAX_PRICE_CENTS = 2_147_483_647

_STATIC_SEGMENT_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")
_BRL_THOUSANDS_COMMA_PATTERN = re.compile(r"^\d{1,3}(\.\d{3})*(,\d{1,2})?$")
_BRL_COMMA_PATTERN = re.compile(r"^\d+(,\d{1,2})?$")
_BRL_DOT_PATTERN = re.compile(r"^\d+(\.\d{1,2})?$")


class CatalogValidationError(ValueError):
    def __init__(self, *, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


class ImageUrlResolver(Protocol):
    def resolve(self, storage_key: str) -> str | None: ...


class LocalStaticImageUrlResolver:
    def resolve(self, storage_key: str) -> str | None:
        cleaned = storage_key.strip()
        if not cleaned.startswith("static/"):
            return None
        if "\\" in cleaned or ".." in cleaned or ":" in cleaned or "?" in cleaned or "#" in cleaned:
            return None
        segments = cleaned.split("/")
        if len(segments) < 2:
            return None
        for segment in segments:
            if not segment or segment in {".", ".."}:
                return None
            if not _STATIC_SEGMENT_PATTERN.fullmatch(segment):
                return None
        return f"/{cleaned}"


def format_brl(price_cents: int) -> str:
    sign = "-" if price_cents < 0 else ""
    reais, centavos = divmod(abs(price_cents), 100)
    reais_str = f"{reais:,}".replace(",", ".")
    return f"{sign}R$ {reais_str},{centavos:02d}"


def parse_brl_to_cents(raw: str | None, *, field: str) -> int | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    if cleaned.lower().startswith("r$"):
        cleaned = cleaned[2:].strip()
    if not cleaned:
        return None

    normalized: str
    if "," in cleaned and "." in cleaned:
        if not _BRL_THOUSANDS_COMMA_PATTERN.fullmatch(cleaned):
            raise CatalogValidationError(
                field=field,
                message="Informe um preço válido em reais (ex.: 499,90).",
            )
        normalized = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        if not _BRL_COMMA_PATTERN.fullmatch(cleaned):
            raise CatalogValidationError(
                field=field,
                message="Informe um preço válido em reais (ex.: 499,90).",
            )
        normalized = cleaned.replace(",", ".")
    elif "." in cleaned:
        if not _BRL_DOT_PATTERN.fullmatch(cleaned):
            raise CatalogValidationError(
                field=field,
                message="Informe um preço válido em reais (ex.: 499.90).",
            )
        normalized = cleaned
    else:
        if not cleaned.isdigit():
            raise CatalogValidationError(
                field=field,
                message="Informe um preço não negativo em reais.",
            )
        normalized = cleaned

    try:
        amount = Decimal(normalized)
    except InvalidOperation as error:
        raise CatalogValidationError(
            field=field,
            message="Informe um preço válido em reais.",
        ) from error

    cents = int(amount * 100)
    if cents < 0 or cents > MAX_PRICE_CENTS:
        raise CatalogValidationError(
            field=field,
            message="Preço fora do intervalo permitido.",
        )
    return cents


def normalize_search_query(raw: str | None) -> str | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    if len(cleaned) > MAX_SEARCH_QUERY_LENGTH:
        raise CatalogValidationError(
            field="q",
            message=f"O termo de busca deve ter no máximo {MAX_SEARCH_QUERY_LENGTH} caracteres.",
        )
    return cleaned


def normalize_category_slug(raw: str | None) -> str | None:
    if raw is None:
        return None
    cleaned = raw.strip().lower()
    return cleaned or None


def normalize_sort(raw: str | None) -> SortOrder:
    if raw is None or not raw.strip():
        return "name_asc"
    cleaned = raw.strip()
    if cleaned == "name_asc":
        return "name_asc"
    if cleaned == "price_asc":
        return "price_asc"
    if cleaned == "price_desc":
        return "price_desc"
    if cleaned == "newest":
        return "newest"
    raise CatalogValidationError(field="sort", message="Ordenação inválida.")


@dataclass(frozen=True)
class CategoryRef:
    id: int
    name: str
    slug: str
    description: str | None = None


@dataclass(frozen=True)
class CategorySummary:
    id: int
    name: str
    slug: str
    description: str | None
    active_products_count: int


@dataclass(frozen=True)
class ProductImageRecord:
    id: int
    storage_key: str
    alt_text: str
    position: int
    is_primary: bool


@dataclass(frozen=True)
class ProductImageView:
    id: int
    url: str
    alt_text: str
    position: int
    is_primary: bool


@dataclass(frozen=True)
class ProductRecord:
    id: int
    slug: str
    name: str
    description: str | None
    price_cents: int
    stock_quantity: int
    active: bool
    category: CategoryRef
    images: tuple[ProductImageRecord, ...]


@dataclass(frozen=True)
class ProductSummary:
    id: int
    slug: str
    name: str
    description: str | None
    price_cents: int
    price_formatted: str
    stock_quantity: int
    in_stock: bool
    category: CategoryRef
    primary_image: ProductImageView | None


@dataclass(frozen=True)
class ProductDetail:
    id: int
    slug: str
    name: str
    description: str | None
    price_cents: int
    price_formatted: str
    stock_quantity: int
    in_stock: bool
    category: CategoryRef
    images: tuple[ProductImageView, ...]


@dataclass(frozen=True)
class ProductFilter:
    q: str | None = None
    category: str | None = None
    min_price_cents: int | None = None
    max_price_cents: int | None = None
    sort: SortOrder = "name_asc"
    page: int = DEFAULT_PAGE
    page_size: int = DEFAULT_PAGE_SIZE

    def __post_init__(self) -> None:
        if self.q is not None and len(self.q) > MAX_SEARCH_QUERY_LENGTH:
            raise CatalogValidationError(
                field="q",
                message=(
                    f"O termo de busca deve ter no máximo {MAX_SEARCH_QUERY_LENGTH} caracteres."
                ),
            )
        if self.min_price_cents is not None and (
            self.min_price_cents < 0 or self.min_price_cents > MAX_PRICE_CENTS
        ):
            raise CatalogValidationError(
                field="min_price_cents",
                message="Preço mínimo inválido.",
            )
        if self.max_price_cents is not None and (
            self.max_price_cents < 0 or self.max_price_cents > MAX_PRICE_CENTS
        ):
            raise CatalogValidationError(
                field="max_price_cents",
                message="Preço máximo inválido.",
            )
        if (
            self.min_price_cents is not None
            and self.max_price_cents is not None
            and self.min_price_cents > self.max_price_cents
        ):
            raise CatalogValidationError(
                field="price_range",
                message="O preço mínimo não pode ser maior que o preço máximo.",
            )
        if self.page < 1:
            raise CatalogValidationError(
                field="page",
                message="A página deve ser maior ou igual a 1.",
            )
        if self.page_size < 1 or self.page_size > MAX_PAGE_SIZE:
            raise CatalogValidationError(
                field="page_size",
                message=f"O tamanho da página deve estar entre 1 e {MAX_PAGE_SIZE}.",
            )


@dataclass(frozen=True)
class PaginationMeta:
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_previous: bool
    has_next: bool

    @classmethod
    def build(cls, *, page: int, page_size: int, total_items: int) -> "PaginationMeta":
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        has_previous = page > 1 and total_items > 0
        has_next = page < total_pages
        return cls(
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
            has_previous=has_previous,
            has_next=has_next,
        )


@dataclass(frozen=True)
class PaginatedProducts:
    items: tuple[ProductSummary, ...]
    pagination: PaginationMeta
    filters: ProductFilter
