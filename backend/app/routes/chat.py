"""Chat endpoint for asking questions grounded in an uploaded resume session."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.routes.resume import (
    _get_runtime_settings,
    get_groq_client_factory,
    get_session_store,
)
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import answer_resume_question
from app.services.groq_client import GroqClient, GroqServiceError
from app.services.session_store import SessionNotFoundError, SessionStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Ask a question grounded in the uploaded resume for a session",
)
def chat_with_resume(
    request: Request,
    payload: ChatRequest,
    session_store: SessionStore = Depends(get_session_store),
    groq_client_factory=Depends(get_groq_client_factory),
) -> ChatResponse:
    """Answer a resume-grounded question using backend-maintained session history."""
    settings = _get_runtime_settings(request)

    if len(payload.question) > settings.max_question_chars:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Question exceeds the maximum allowed length of {settings.max_question_chars} characters.",
        )

    try:
        # Verify the session exists and is active before constructing/calling Groq.
        session_store.get_session_context(payload.session_id)
        groq_client: GroqClient = groq_client_factory()
        answer = answer_resume_question(
            session_id=payload.session_id,
            question=payload.question,
            session_store=session_store,
            groq_client=groq_client,
            max_tokens=settings.groq_max_tokens_chat,
        )
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    # Log only non-sensitive metadata; never log questions, answers, or resume PII.
    logger.info(
        "Handled chat turn for session_id=%s (question_chars=%d, answer_chars=%d)",
        payload.session_id,
        len(payload.question),
        len(answer),
    )

    return ChatResponse(session_id=payload.session_id, answer=answer)
