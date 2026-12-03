"""Health check endpoint router."""

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.schemas.common import HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check backend health",
)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return a minimal status response confirming the backend is running."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        environment=settings.app_env,
    )
