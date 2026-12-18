from typing import Literal

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

router = APIRouter(tags=["health"])


class LiveResponse(BaseModel):
    status: Literal["ok"]


class ReadyResponse(BaseModel):
    status: Literal["ready", "unavailable"]
    database: Literal["ok", "error"]


@router.get("/health/live", response_model=LiveResponse)
def health_live() -> LiveResponse:
    return LiveResponse(status="ok")


@router.get(
    "/health/ready",
    response_model=ReadyResponse,
    responses={503: {"model": ReadyResponse}},
)
def health_ready(request: Request) -> JSONResponse:
    is_healthy: bool = request.app.state.database.check_health()
    if is_healthy:
        body = ReadyResponse(status="ready", database="ok")
        return JSONResponse(status_code=status.HTTP_200_OK, content=body.model_dump())
    body = ReadyResponse(status="unavailable", database="error")
    return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=body.model_dump())
