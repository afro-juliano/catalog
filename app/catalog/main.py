import logging
import re
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Protocol

from fastapi import FastAPI, Request, Response
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

from catalog.api.catalog import router as catalog_api_router
from catalog.api.health import router as health_router
from catalog.api.status import router as status_router
from catalog.config import Settings, get_settings
from catalog.db.repository import SqlAlchemyCatalogRepository
from catalog.db.session import CatalogCounts, Database
from catalog.domain import (
    CatalogRepository,
    CatalogService,
    CategorySummary,
    LocalStaticImageUrlResolver,
    ProductFilter,
    ProductRecord,
)
from catalog.logging import configure_logging, request_id_context
from catalog.metrics import MetricsRegistry
from catalog.web.routes import router as web_router

REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
STATIC_DIR = Path(__file__).resolve().parent / "web" / "static"
PROMETHEUS_CONTENT_TYPE = "text/plain; version=0.0.4; charset=utf-8"
ACCESS_LOGGER = logging.getLogger("catalog.http")


class DatabaseClient(Protocol):
    def check_health(self) -> bool: ...
    def get_counts(self) -> CatalogCounts: ...
    def dispose(self) -> None: ...


class _EmptyCatalogRepository:
    def list_categories(self) -> list[CategorySummary]:
        return []

    def list_active_products(self, filters: ProductFilter) -> tuple[list[ProductRecord], int]:
        return ([], 0)

    def get_active_product_by_slug(self, slug: str) -> ProductRecord | None:
        return None


def resolve_request_id(header_value: str | None) -> str:
    if header_value and REQUEST_ID_PATTERN.fullmatch(header_value):
        return header_value
    return str(uuid.uuid4())


def create_app(
    *,
    settings: Settings | None = None,
    database: DatabaseClient | None = None,
    catalog_repository: CatalogRepository | None = None,
    catalog_service: CatalogService | None = None,
) -> FastAPI:
    active_settings = settings or get_settings()
    configure_logging(active_settings.log_level)
    active_database: DatabaseClient = database or Database(active_settings.database_url)
    owns_database = database is None
    metrics = MetricsRegistry(
        app_version=active_settings.app_version,
        environment=active_settings.app_env,
    )
    if catalog_service is not None:
        active_catalog_service = catalog_service
    else:
        active_repository: CatalogRepository
        if catalog_repository is not None:
            active_repository = catalog_repository
        elif isinstance(active_database, Database):
            active_repository = SqlAlchemyCatalogRepository(active_database.session_factory)
        else:
            active_repository = _EmptyCatalogRepository()
        active_catalog_service = CatalogService(
            repository=active_repository,
            image_resolver=LocalStaticImageUrlResolver(),
            metrics=metrics,
        )

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.settings = active_settings
        application.state.database = active_database
        application.state.metrics = metrics
        application.state.catalog_service = active_catalog_service
        try:
            yield
        finally:
            if owns_database:
                active_database.dispose()

    application = FastAPI(
        title="Catálogo de Produtos",
        version=active_settings.app_version,
        lifespan=lifespan,
    )
    application.state.settings = active_settings
    application.state.database = active_database
    application.state.metrics = metrics
    application.state.catalog_service = active_catalog_service

    @application.middleware("http")
    async def observability_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = resolve_request_id(request.headers.get("X-Request-ID"))
        token = request_id_context.set(request_id)
        started_at = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            duration_seconds = time.perf_counter() - started_at
            route = request.scope.get("route")
            route_path = getattr(route, "path", request.url.path)
            metrics.observe_request(
                method=request.method,
                path=str(route_path),
                status_code=status_code,
                duration_seconds=duration_seconds,
            )
            ACCESS_LOGGER.info(
                "http_request",
                extra={
                    "extra_fields": {
                        "event": "http_request",
                        "method": request.method,
                        "path": str(route_path),
                        "status_code": status_code,
                        "duration_ms": round(duration_seconds * 1000, 3),
                    }
                },
            )
            request_id_context.reset(token)

    @application.get("/metrics", include_in_schema=False)
    def prometheus_metrics(request: Request) -> PlainTextResponse:
        registry: MetricsRegistry = request.app.state.metrics
        return PlainTextResponse(
            content=registry.render_prometheus(),
            media_type=PROMETHEUS_CONTENT_TYPE,
        )

    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    application.include_router(health_router)
    application.include_router(status_router)
    application.include_router(catalog_api_router)
    application.include_router(web_router)
    return application


app = create_app()
