"""Pydantic schemas for the ATS Compatibility Score Analyzer."""

from typing import Literal

from pydantic import BaseModel, Field

ATS_SCORE_DISCLAIMER = (
    "Estimated resume-quality assessment based on measurable content and formatting checks. "
    "This score is for guidance only and does not guarantee actual ATS parsing or shortlisting."
)


class AtsCategoryScore(BaseModel):
    """Measurable score breakdown for a single ATS evaluation category."""

    id: str
    name: str
    score: int = Field(ge=0)
    max_score: int = Field(gt=0)
    percentage: int = Field(ge=0, le=100)
    status: Literal["strong", "fair", "weak"]
    passed_checks: list[str] = Field(default_factory=list)
    missing_or_weak: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


class AtsObjectiveAnalysis(BaseModel):
    """Deterministic, rule-based ATS analysis computed strictly in Python."""

    categories: list[AtsCategoryScore] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    missing_or_weak_sections: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class AtsQualitativeFeedback(BaseModel):
    """AI-generated qualitative resume feedback grounded in the uploaded resume."""

    strengths: list[str] = Field(default_factory=list)
    areas_for_improvement: list[str] = Field(default_factory=list)
    actionable_recommendations: list[str] = Field(default_factory=list)


class AtsAnalysisResponse(BaseModel):
    """Complete ATS Compatibility Score response combining objective checks and AI feedback."""

    session_id: str
    label: str = "ATS Compatibility Score"
    disclaimer: str = ATS_SCORE_DISCLAIMER
    overall_score: int = Field(ge=0, le=100)
    score_band: Literal["Strong", "Good", "Needs Improvement"]
    objective_analysis: AtsObjectiveAnalysis
    ai_feedback: AtsQualitativeFeedback | None = None
    ai_feedback_status: Literal["available", "unavailable"]
    ai_feedback_notice: str | None = None
