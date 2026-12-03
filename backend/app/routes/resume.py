"""Resume upload, text extraction, AI parsing, and session lifecycle endpoints."""

import logging
from collections.abc import Callable

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.config import Settings, get_settings
from app.schemas.resume import ResumeUploadResponse, SessionDeleteResponse
from app.services.groq_client import GroqClient, GroqServiceError
from app.services.pdf_extractor import PdfExtractionError, extract_text_from_pdf
from app.services.resume_parser import ResumeParsingError, parse_resume_text
from app.services.session_store import (
    SessionCapacityError,
    SessionNotFoundError,
    SessionStore,
)
from app.utils.file_validation import FileValidationError, read_and_validate_pdf_bytes

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/resume", tags=["resume"])


def _get_runtime_settings(request: Request) -> Settings:
    """Read app-scoped settings (supporting test overrides) with global fallback."""
    return getattr(request.app.state, "settings", None) or get_settings()


def get_session_store(request: Request) -> SessionStore:
    """Return the app-scoped in-memory SessionStore."""
    store = getattr(request.app.state, "session_store", None)
    if store is None:
        settings = _get_runtime_settings(request)
        store = SessionStore(
            ttl_minutes=settings.session_ttl_minutes,
            max_sessions=settings.max_sessions,
            max_chat_history=settings.max_chat_history,
        )
        request.app.state.session_store = store
    return store


def get_groq_client_factory(request: Request) -> Callable[[], GroqClient]:
    """Return a factory that constructs a GroqClient only after validation succeeds."""
    settings = _get_runtime_settings(request)

    def _create_client() -> GroqClient:
        return GroqClient(
            api_key=settings.groq_api_key.get_secret_value(),
            model=settings.groq_model,
            timeout_seconds=settings.groq_timeout_seconds,
        )

    return _create_client


@router.post(
    "/upload",
    response_model=ResumeUploadResponse,
    summary="Upload a PDF resume, extract text, parse structured data, and create a session",
)
async def upload_resume(
    request: Request,
    file: UploadFile = File(..., description="PDF resume file to extract and parse."),
    session_store: SessionStore = Depends(get_session_store),
    groq_client_factory: Callable[[], GroqClient] = Depends(get_groq_client_factory),
) -> ResumeUploadResponse:
    """Validate an uploaded PDF resume in memory, parse with Groq, and start a session."""
    settings = _get_runtime_settings(request)

    try:
        filename, pdf_bytes = await read_and_validate_pdf_bytes(
            upload_file=file,
            max_size_bytes=settings.max_upload_size_bytes,
        )
        extraction = await run_in_threadpool(
            extract_text_from_pdf,
            pdf_bytes,
            max_pages=settings.max_pdf_pages,
            max_extracted_chars=settings.max_extracted_chars,
        )
        session_store.ensure_capacity()
        groq_client = groq_client_factory()
        structured_resume = await run_in_threadpool(
            parse_resume_text,
            extracted_text=extraction.text,
            groq_client=groq_client,
            max_tokens=settings.groq_max_tokens_parse,
        )
        session = session_store.create_session(
            filename=filename,
            extracted_text=extraction.text,
            structured_resume=structured_resume,
            page_count=extraction.page_count,
        )
    except FileValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except PdfExtractionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except SessionCapacityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except ResumeParsingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    finally:
        await file.close()

    # Log only non-sensitive metadata; never log extracted resume text, PII, or secrets.
    logger.info(
        "Created session_id=%s (pages=%d, characters=%d, education=%d, experience=%d, projects=%d, certifications=%d)",
        session.session_id,
        extraction.page_count,
        extraction.character_count,
        len(structured_resume.education),
        len(structured_resume.work_experience),
        len(structured_resume.projects),
        len(structured_resume.certifications),
    )

    return ResumeUploadResponse(
        success=True,
        session_id=session.session_id,
        filename=filename,
        extracted_text=extraction.text,
        page_count=extraction.page_count,
        character_count=extraction.character_count,
        structured_resume=structured_resume,
    )


@router.delete(
    "/{session_id}",
    response_model=SessionDeleteResponse,
    summary="Delete an active resume session and its conversation history",
)
def delete_resume_session(
    session_id: str,
    session_store: SessionStore = Depends(get_session_store),
) -> SessionDeleteResponse:
    """Delete a resume session and its chat history from in-memory storage."""
    try:
        session_store.delete_session(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    logger.info("Deleted resume session_id=%s", session_id)
    return SessionDeleteResponse(
        success=True,
        session_id=session_id,
        message="Resume session and conversation history deleted.",
    )
