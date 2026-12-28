from pathlib import Path
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import SQLAlchemyError

from catalog.domain import (
    DEFAULT_PAGE,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    CatalogService,
    CatalogValidationError,
    ProductFilter,
    ProductImageView,
    normalize_category_slug,
    normalize_search_query,
    normalize_sort,
    parse_brl_to_cents,
)

WEB_DIR = Path(__file__).resolve().parent
TEMPLATES = Jinja2Templates(directory=str(WEB_DIR / "templates"))

SORT_OPTIONS: tuple[tuple[str, str], ...] = (
    ("name_asc", "Nome (A–Z)"),
    ("price_asc", "Menor preço"),
    ("price_desc", "Maior preço"),
    ("newest", "Mais recentes"),
)

router = APIRouter(tags=["web"])


def _parse_positive_int(
    raw: str | None,
    *,
    default: int,
    field: str,
    max_value: int | None = None,
) -> int:
    if raw is None or not raw.strip():
        return default
    cleaned = raw.strip()
    if not cleaned.isdigit():
        raise CatalogValidationError(
            field=field,
            message=f"Valor inválido para {field}.",
        )
    value = int(cleaned)
    if value < 1 or (max_value is not None and value > max_value):
        raise CatalogValidationError(
            field=field,
            message=f"Valor fora do intervalo permitido para {field}.",
        )
    return value


def _build_catalog_url(
    *,
    q: str = "",
    category: str = "",
    min_price: str = "",
    max_price: str = "",
    sort: str = "name_asc",
    page: int = DEFAULT_PAGE,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> str:
    params: dict[str, str] = {}
    if q.strip():
        params["q"] = q.strip()
    if category.strip():
        params["category"] = category.strip().lower()
    if min_price.strip():
        params["min_price"] = min_price.strip()
    if max_price.strip():
        params["max_price"] = max_price.strip()
    if sort and sort != "name_asc":
        params["sort"] = sort
    if page > 1:
        params["page"] = str(page)
    if page_size != DEFAULT_PAGE_SIZE:
        params["page_size"] = str(page_size)
    if not params:
        return "/"
    return f"/?{urlencode(params)}"


def _select_gallery_image(
    images: tuple[ProductImageView, ...],
    raw_image_id: str | None,
) -> ProductImageView | None:
    if not images:
        return None
    if raw_image_id and raw_image_id.strip().isdigit():
        requested_id = int(raw_image_id.strip())
        for image in images:
            if image.id == requested_id:
                return image
    return images[0]


@router.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    q: str | None = None,
    category: str | None = None,
    min_price: str | None = None,
    max_price: str | None = None,
    sort: str | None = None,
    page: str | None = None,
    page_size: str | None = None,
) -> HTMLResponse:
    service: CatalogService = request.app.state.catalog_service
    is_htmx = (
        request.headers.get("HX-Request") == "true"
        and request.headers.get("HX-Boosted") != "true"
    )
    form_values = {
        "q": (q or "").strip(),
        "category": (category or "").strip().lower(),
        "min_price": (min_price or "").strip(),
        "max_price": (max_price or "").strip(),
        "sort": (sort or "name_asc").strip() or "name_asc",
    }

    try:
        categories = service.list_categories()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable.",
        ) from error

    validation_error: str | None = None
    result = None
    status_code = status.HTTP_200_OK
    parsed_page_size = DEFAULT_PAGE_SIZE

    try:
        parsed_page = _parse_positive_int(page, default=DEFAULT_PAGE, field="page")
        parsed_page_size = _parse_positive_int(
            page_size,
            default=DEFAULT_PAGE_SIZE,
            field="page_size",
            max_value=MAX_PAGE_SIZE,
        )
        product_filter = ProductFilter(
            q=normalize_search_query(q),
            category=normalize_category_slug(category),
            min_price_cents=parse_brl_to_cents(min_price, field="min_price"),
            max_price_cents=parse_brl_to_cents(max_price, field="max_price"),
            sort=normalize_sort(sort),
            page=parsed_page,
            page_size=parsed_page_size,
        )
    except CatalogValidationError as error:
        validation_error = error.message
        status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    else:
        try:
            result = service.list_products(product_filter)
        except SQLAlchemyError as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database unavailable.",
            ) from error

    pagination_links: list[dict[str, object]] = []
    previous_url: str | None = None
    next_url: str | None = None
    if result is not None and result.pagination.total_pages > 0:
        if result.pagination.has_previous:
            previous_url = _build_catalog_url(
                q=form_values["q"],
                category=form_values["category"],
                min_price=form_values["min_price"],
                max_price=form_values["max_price"],
                sort=form_values["sort"],
                page=result.pagination.page - 1,
                page_size=parsed_page_size,
            )
        if result.pagination.has_next:
            next_url = _build_catalog_url(
                q=form_values["q"],
                category=form_values["category"],
                min_price=form_values["min_price"],
                max_price=form_values["max_price"],
                sort=form_values["sort"],
                page=result.pagination.page + 1,
                page_size=parsed_page_size,
            )
        for page_number in range(1, result.pagination.total_pages + 1):
            pagination_links.append(
                {
                    "number": page_number,
                    "current": page_number == result.pagination.page,
                    "url": _build_catalog_url(
                        q=form_values["q"],
                        category=form_values["category"],
                        min_price=form_values["min_price"],
                        max_price=form_values["max_price"],
                        sort=form_values["sort"],
                        page=page_number,
                        page_size=parsed_page_size,
                    ),
                }
            )

    has_active_filters = any(
        (
            bool(form_values["q"]),
            bool(form_values["category"]),
            bool(form_values["min_price"]),
            bool(form_values["max_price"]),
            form_values["sort"] != "name_asc",
        )
    )
    template_name = "_catalog_results.html" if is_htmx else "index.html"
    response = TEMPLATES.TemplateResponse(
        request=request,
        name=template_name,
        status_code=status_code,
        context={
            "title": "Catálogo de Produtos",
            "categories": categories,
            "sort_options": SORT_OPTIONS,
            "form_values": form_values,
            "result": result,
            "validation_error": validation_error,
            "pagination_links": pagination_links,
            "previous_url": previous_url,
            "next_url": next_url,
            "has_active_filters": has_active_filters,
        },
    )
    response.headers["Vary"] = "HX-Request"
    return response


@router.get("/produtos/{slug}", response_class=HTMLResponse)
def product_detail(
    slug: str,
    request: Request,
    image: str | None = None,
) -> HTMLResponse:
    service: CatalogService = request.app.state.catalog_service
    try:
        product = service.get_product_detail(slug)
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable.",
        ) from error

    if product is None:
        return TEMPLATES.TemplateResponse(
            request=request,
            name="not_found.html",
            status_code=status.HTTP_404_NOT_FOUND,
            context={
                "title": "Produto não encontrado — Catálogo de Produtos",
                "missing_slug": slug,
            },
        )

    selected_image = _select_gallery_image(product.images, image)
    is_gallery_fragment = (
        request.headers.get("HX-Request") == "true"
        and request.headers.get("HX-Target") == "product-gallery"
    )
    template_name = "_product_gallery.html" if is_gallery_fragment else "product_detail.html"
    response = TEMPLATES.TemplateResponse(
        request=request,
        name=template_name,
        context={
            "title": f"{product.name} — Catálogo de Produtos",
            "product": product,
            "selected_image": selected_image,
        },
    )
    response.headers["Vary"] = "HX-Request, HX-Target"
    return response
