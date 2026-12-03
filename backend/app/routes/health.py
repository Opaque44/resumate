"""Health check endpoint router."""

from fastapi import APIRouter, Request

from app.config import get_settings
from app.schemas.common import HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check backend health",
)
def health_check(request: Request) -> HealthResponse:
    """Return a minimal status response confirming the backend is running."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        environment=settings.app_env,
    )
