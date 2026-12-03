"""FastAPI application entry point for ResuMate."""

import json
import logging
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import Settings, get_settings
from app.routes.ats import router as ats_router
from app.routes.chat import router as chat_router
from app.routes.health import router as health_router
from app.routes.job_match import router as job_match_router
from app.routes.resume import router as resume_router
from app.schemas.common import ErrorResponse
from app.services.session_store import SessionStore
from app.utils.logging_config import setup_logging

logger = logging.getLogger(__name__)


def _sanitize_log_path(path: str) -> str:
    """Mask session IDs and strip control characters before writing paths to logs."""
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", "", path)
    return re.sub(r"(/api/resume/)([^/]+)", r"\1<session_id>", cleaned)


class SecurityHeadersMiddleware:
    """Attach defensive HTTP security headers and no-store cache policy for API routes."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")

        async def send_with_headers(message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing_keys = {key.lower() for key, _ in headers}
                required_headers = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                ]
                if path.startswith("/api/"):
                    required_headers.append((b"cache-control", b"no-store"))

                for header_name, header_val in required_headers:
                    if header_name not in existing_keys:
                        headers.append((header_name, header_val))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)


class JsonBodySizeLimitMiddleware:
    """Enforce a strict byte ceiling on non-multipart request bodies (HTTP 413)."""

    def __init__(self, app, *, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def _send_payload_too_large(self, send) -> None:
        max_kb = max(1, self.max_bytes // 1024)
        payload = ErrorResponse(
            detail=f"Request body exceeds the maximum allowed size of {max_kb} KB.",
            error_code="http_413",
        )
        body = json.dumps(payload.model_dump()).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": status.HTTP_413_CONTENT_TOO_LARGE,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body, "more_body": False})

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "").upper()
        path = scope.get("path", "")
        if method not in {"POST", "PUT", "PATCH"} or path.startswith("/api/resume/upload"):
            await self.app(scope, receive, send)
            return

        headers = {key.lower(): val for key, val in scope.get("headers", [])}
        content_type = headers.get(b"content-type", b"").decode("latin-1").lower()
        if "multipart/form-data" in content_type:
            await self.app(scope, receive, send)
            return

        content_length_raw = headers.get(b"content-length")
        if content_length_raw is not None:
            try:
                if int(content_length_raw) > self.max_bytes:
                    await self._send_payload_too_large(send)
                    return
            except ValueError:
                pass

        # Read stream chunks directly so missing or misleading Content-Length headers cannot bypass the limit.
        chunks: list[bytes] = []
        total_bytes = 0
        while True:
            message = await receive()
            msg_type = message.get("type")
            if msg_type == "http.disconnect":
                return
            if msg_type != "http.request":
                continue

            chunk = message.get("body", b"")
            total_bytes += len(chunk)
            if total_bytes > self.max_bytes:
                await self._send_payload_too_large(send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break

        full_body = b"".join(chunks)
        body_replayed = False

        async def replay_receive():
            nonlocal body_replayed
            if not body_replayed:
                body_replayed = True
                return {"type": "http.request", "body": full_body, "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Log application startup and shutdown lifecycle events."""
    settings = getattr(app.state, "settings", None) or get_settings()
    logger.info(
        "Starting %s (env=%s, cors_origins=%s)",
        settings.app_name,
        settings.app_env,
        settings.cors_origins,
    )
    yield
    logger.info("Shutting down %s", settings.app_name)


def register_exception_handlers(app: FastAPI) -> None:
    """Register consistent JSON error handlers without leaking raw user input or PII."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        logger.warning(
            "HTTP %s on %s %s",
            exc.status_code,
            request.method,
            _sanitize_log_path(request.url.path),
        )
        payload = ErrorResponse(
            detail=str(exc.detail),
            error_code=f"http_{exc.status_code}",
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Log only field locations and error types — never log raw user input values.
        sanitized_errors = [
            {"loc": err.get("loc"), "type": err.get("type")}
            for err in exc.errors()
        ]
        logger.warning(
            "Validation error on %s %s: %s",
            request.method,
            _sanitize_log_path(request.url.path),
            sanitized_errors,
        )
        payload = ErrorResponse(
            detail="Invalid request data.",
            error_code="validation_error",
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=payload.model_dump(),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception(
            "Unhandled server error on %s %s",
            request.method,
            _sanitize_log_path(request.url.path),
        )
        payload = ErrorResponse(
            detail="An unexpected internal error occurred.",
            error_code="internal_server_error",
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(),
        )


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = settings_override or get_settings()
    setup_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Backend API for ResuMate, an AI-powered resume assistant.",
        lifespan=lifespan,
    )
    application.state.settings = settings
    application.state.session_store = SessionStore(
        ttl_minutes=settings.session_ttl_minutes,
        max_sessions=settings.max_sessions,
        max_chat_history=settings.max_chat_history,
    )

    application.add_middleware(JsonBodySizeLimitMiddleware, max_bytes=settings.max_json_body_bytes)
    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(resume_router)
    application.include_router(ats_router)
    application.include_router(job_match_router)
    application.include_router(chat_router)

    return application


app = create_app()
