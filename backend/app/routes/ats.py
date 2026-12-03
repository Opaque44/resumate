"""ATS Compatibility Score Analyzer endpoints."""

import logging
from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.routes.resume import (
    _get_runtime_settings,
    get_groq_client_factory,
    get_session_store,
)
from app.schemas.ats import ATS_SCORE_DISCLAIMER, AtsAnalysisResponse
from app.services.ats_advisor import generate_qualitative_feedback
from app.services.ats_scorer import compute_objective_ats_analysis
from app.services.groq_client import GroqClient
from app.services.session_store import SessionNotFoundError, SessionStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/resume", tags=["ats"])


@router.post(
    "/{session_id}/ats",
    response_model=AtsAnalysisResponse,
    summary="Analyze ATS compatibility for an active resume session",
)
def analyze_resume_ats(
    session_id: str,
    request: Request,
    refresh: bool = Query(
        default=False,
        description="Re-run ATS analysis even if a cached result exists on this session.",
    ),
    session_store: SessionStore = Depends(get_session_store),
    groq_client_factory: Callable[[], GroqClient] = Depends(get_groq_client_factory),
) -> AtsAnalysisResponse:
    """Run deterministic ATS scoring plus optional grounded AI qualitative feedback."""
    settings = _get_runtime_settings(request)
    try:
        session = session_store.get_session_context(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    if not refresh and session.ats_analysis is not None:
        return session.ats_analysis

    overall_score, score_band, objective_analysis = compute_objective_ats_analysis(
        structured_resume=session.structured_resume,
        extracted_text=session.extracted_text,
        page_count=session.page_count,
    )

    ai_feedback, ai_status, ai_notice = generate_qualitative_feedback(
        session=session,
        overall_score=overall_score,
        objective_analysis=objective_analysis,
        groq_client_factory=groq_client_factory,
        max_tokens=settings.groq_max_tokens_ats,
    )

    analysis = AtsAnalysisResponse(
        session_id=session.session_id,
        label="ATS Compatibility Score",
        disclaimer=ATS_SCORE_DISCLAIMER,
        overall_score=overall_score,
        score_band=score_band,
        objective_analysis=objective_analysis,
        ai_feedback=ai_feedback,
        ai_feedback_status=ai_status,
        ai_feedback_notice=ai_notice,
    )

    try:
        session_store.save_ats_analysis(
            session_id=session.session_id,
            ats_analysis=analysis,
        )
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    logger.info(
        "Computed ATS Compatibility Score for session_id=%s (score=%d, ai_feedback=%s)",
        session.session_id,
        overall_score,
        ai_status,
    )
    return analysis
