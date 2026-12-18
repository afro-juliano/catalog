from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import SQLAlchemyError

WEB_DIR = Path(__file__).resolve().parent
TEMPLATES = Jinja2Templates(directory=str(WEB_DIR / "templates"))

router = APIRouter(tags=["web"])


@router.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    settings = request.app.state.settings
    try:
        counts = request.app.state.database.get_counts()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable.",
        ) from error
    return TEMPLATES.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "title": "Catálogo de Produtos",
            "environment": settings.app_env,
            "version": settings.app_version,
            "categories_count": counts.categories,
            "products_count": counts.products,
        },
    )
