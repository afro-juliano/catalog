from typing import Literal

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

router = APIRouter(prefix="/api/v1", tags=["catalog"])


class StatusResponse(BaseModel):
    status: Literal["ok"]
    environment: str
    version: str
    categories_count: int
    products_count: int


@router.get("/status", response_model=StatusResponse)
def catalog_status(request: Request) -> StatusResponse:
    settings = request.app.state.settings
    try:
        counts = request.app.state.database.get_counts()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable.",
        ) from error
    return StatusResponse(
        status="ok",
        environment=settings.app_env,
        version=settings.app_version,
        categories_count=counts.categories,
        products_count=counts.products,
    )
