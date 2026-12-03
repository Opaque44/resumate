"""Shared API response schemas."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Simple health status payload without exposing secrets."""

    status: str
    service: str
    environment: str


class ErrorResponse(BaseModel):
    """Consistent error response structure returned by exception handlers."""

    detail: str
    error_code: str
