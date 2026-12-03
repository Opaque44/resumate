"""Job Description Matching endpoint."""

import logging
from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.routes.resume import (
    _get_runtime_settings,
    get_groq_client_factory,
    get_session_store,
)
from app.schemas.job_match import (
    JOB_MATCH_DISCLAIMER,
    JobMatchRequest,
    JobMatchResponse,
)
from app.services.groq_client import GroqClient
from app.services.job_match_advisor import generate_job_match_insights
from app.services.job_matcher import compute_job_match, compute_job_match_cache_key
from app.services.session_store import SessionNotFoundError, SessionStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/resume", tags=["job-match"])


@router.post(
    "/{session_id}/match",
    response_model=JobMatchResponse,
    summary="Compare an active resume session against a target job description",
)
def match_resume_to_job(
    session_id: str,
    payload: JobMatchRequest,
    request: Request,
    refresh: bool = Query(
        default=False,
        description="Re-run job matching even if an identical request is cached in this session.",
    ),
    session_store: SessionStore = Depends(get_session_store),
    groq_client_factory: Callable[[], GroqClient] = Depends(get_groq_client_factory),
) -> JobMatchResponse:
    """Run deterministic resume-to-JD matching plus optional grounded AI commentary."""
    settings = _get_runtime_settings(request)

    if len(payload.job_description) > settings.max_job_description_chars:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Job description exceeds the maximum allowed length of "
                f"{settings.max_job_description_chars} characters."
            ),
        )

    cache_key = compute_job_match_cache_key(
        job_title=payload.job_title,
        company_name=payload.company_name,
        job_description=payload.job_description,
    )

    try:
        session = session_store.get_session_context(session_id)
        if not refresh:
            cached = session_store.get_cached_job_match(
                session_id=session_id,
                cache_key=cache_key,
            )
            if cached is not None:
                return cached.model_copy(update={"cached": True})
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    deterministic = compute_job_match(
        structured_resume=session.structured_resume,
        extracted_text=session.extracted_text,
        job_description=payload.job_description,
    )

    ai_insights, ai_status, ai_notice = generate_job_match_insights(
        session=session,
        job_title=payload.job_title,
        company_name=payload.company_name,
        job_description=payload.job_description,
        deterministic_result=deterministic,
        groq_client_factory=groq_client_factory,
        max_tokens=settings.groq_max_tokens_match,
    )

    response = JobMatchResponse(
        session_id=session.session_id,
        job_title=payload.job_title,
        company_name=payload.company_name,
        label="Job Description Match Score",
        score_explanation=JOB_MATCH_DISCLAIMER,
        overall_score=deterministic["overall_score"],
        match_band=deterministic["match_band"],
        category_scores=deterministic["category_scores"],
        skills_comparison=deterministic["skills_comparison"],
        experience_comparison=deterministic["experience_comparison"],
        education_comparison=deterministic["education_comparison"],
        keyword_analysis=deterministic["keyword_analysis"],
        objective_suggestions=deterministic["objective_suggestions"],
        ai_insights=ai_insights,
        ai_status=ai_status,
        ai_notice=ai_notice,
        cached=False,
    )

    try:
        session_store.save_job_match(
            session_id=session.session_id,
            cache_key=cache_key,
            match_response=response,
        )
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    # Log only non-sensitive metadata; never log JD text, resume text, or PII.
    logger.info(
        "Computed job match for session_id=%s (score=%d, ai_status=%s)",
        session.session_id,
        response.overall_score,
        ai_status,
    )
    return response
