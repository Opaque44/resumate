"""Tests for the deterministic ATS Compatibility Score engine and API endpoint."""

import json
import logging
from types import SimpleNamespace

import groq
import httpx
import pymupdf
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.routes.resume import get_groq_client_factory
from app.schemas.resume import (
    EducationItem,
    PersonalInfo,
    ProjectItem,
    ResumeData,
    SkillsInfo,
    WorkExperienceItem,
)
from app.services.ats_scorer import compute_objective_ats_analysis
from app.services.groq_client import GroqClient


def _sample_multiline_text(word_count: int = 160) -> str:
    line = "Developed FastAPI backend services and React interfaces for student projects."
    lines = [line for _ in range(max(10, word_count // 10))]
    return "\n".join(lines)


def _build_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


def _make_httpx_response(status_code: int) -> httpx.Response:
    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    return httpx.Response(status_code=status_code, request=request)


def test_fresher_with_projects_and_no_certifications_is_not_penalized() -> None:
    """Students/freshers with strong projects and complete education can earn full marks without jobs or certifications."""
    fresher_resume = ResumeData(
        personal_info=PersonalInfo(
            name="Ananya Rao",
            email="ananya@example.com",
            phone="+91-9876543210",
            location="Bengaluru, India",
            professional_summary="Computer Science undergraduate focused on backend APIs and accessible web apps.",
        ),
        skills=SkillsInfo(
            programming_languages=["Python", "JavaScript", "SQL", "Java"],
            frameworks_and_tools=["FastAPI", "React", "Docker", "Git"],
            general_skills=["REST APIs"],
        ),
        education=[
            EducationItem(
                institution="NIT Surathkal",
                degree="B.Tech",
                field_of_study="Computer Science",
                start_year="2022",
                end_year="2026",
                grade_or_cgpa="9.1 CGPA",
            )
        ],
        work_experience=[],
        projects=[
            ProjectItem(
                project_name="ResuMate",
                description=(
                    "Built and deployed an AI resume analyzer that reduced manual review time by 60% "
                    "and served 250+ students."
                ),
                technologies_used=["Python", "FastAPI", "React"],
            ),
            ProjectItem(
                project_name="Campus Queue",
                description=(
                    "Designed and implemented an async ticketing service handling 500+ requests/min "
                    "with 2x faster response times."
                ),
                technologies_used=["Python", "Docker"],
            ),
        ],
        certifications=[],
    )

    score, band, objective = compute_objective_ats_analysis(
        structured_resume=fresher_resume,
        extracted_text=_sample_multiline_text(180),
        page_count=1,
    )

    assert score == 100
    assert band == "Strong"
    by_id = {cat.id: cat for cat in objective.categories}
    assert by_id["experience_and_projects"].score == 20
    assert by_id["education_and_certifications"].score == 10
    assert by_id["section_completeness"].score == 15


def test_experienced_candidate_without_projects_scores_fairly() -> None:
    """Experienced professionals with work history and no separate projects are not penalized."""
    pro_resume = ResumeData(
        personal_info=PersonalInfo(
            name="Vikram Mehta",
            email="vikram@example.com",
            phone="555-0199",
            location="Mumbai",
            professional_summary="Software engineer with experience building distributed Python APIs and cloud tooling.",
        ),
        skills=SkillsInfo(
            programming_languages=["Python", "Go", "SQL", "TypeScript"],
            frameworks_and_tools=["FastAPI", "PostgreSQL", "Docker", "Kubernetes"],
            general_skills=["System Design"],
        ),
        education=[
            EducationItem(
                institution="Pune University",
                degree="B.E.",
                field_of_study="Information Technology",
                start_year="2016",
                end_year="2020",
            )
        ],
        work_experience=[
            WorkExperienceItem(
                company="FinTech Corp",
                job_title="Software Engineer",
                employment_dates="2022 - Present",
                responsibilities=[
                    "Architected payment webhook APIs handling 1000+ requests daily.",
                    "Reduced database query latency by 35% through indexing.",
                ],
            ),
            WorkExperienceItem(
                company="WebWorks",
                job_title="Junior Developer",
                employment_dates="2020 - 2022",
                responsibilities=[
                    "Developed automated test suites and improved deployment speed by 2x.",
                    "Built internal admin dashboards with React.",
                ],
            ),
        ],
        projects=[],
        certifications=[],
    )

    score, band, objective = compute_objective_ats_analysis(
        structured_resume=pro_resume,
        extracted_text=_sample_multiline_text(200),
        page_count=2,
    )

    assert score == 100
    assert band == "Strong"
    by_id = {cat.id: cat for cat in objective.categories}
    assert by_id["experience_and_projects"].score == 20


def test_incomplete_resume_produces_low_score_and_actionable_suggestions() -> None:
    """Sparse resume scores poorly and identifies missing sections without inventing data."""
    sparse_resume = ResumeData(
        personal_info=PersonalInfo(name="Alex"),
        skills=SkillsInfo(general_skills=["Communication"]),
        education=[],
        work_experience=[],
        projects=[],
        certifications=[],
    )

    score, band, objective = compute_objective_ats_analysis(
        structured_resume=sparse_resume,
        extracted_text="Alex Communication\ufffd",
        page_count=5,
    )

    assert score < 30
    assert band == "Needs Improvement"
    assert len(objective.missing_or_weak_sections) >= 4
    assert len(objective.recommendations) >= 4
    by_id = {cat.id: cat for cat in objective.categories}
    assert by_id["formatting_quality"].score == 0


def test_years_are_not_counted_as_impact_metrics() -> None:
    """Calendar years like 2022-2026 must not falsely count as quantified achievement metrics."""
    resume = ResumeData(
        personal_info=PersonalInfo(name="Sam", email="sam@example.com"),
        projects=[
            ProjectItem(
                project_name="Study Notes",
                description="Worked on class notes from 2022 to 2026.",
                technologies_used=["Markdown"],
            )
        ],
    )

    _, _, objective = compute_objective_ats_analysis(
        structured_resume=resume,
        extracted_text="Sam\nsam@example.com\nWorked on class notes from 2022 to 2026.",
        page_count=1,
    )
    by_id = {cat.id: cat for cat in objective.categories}
    assert "No quantified metrics detected" in by_id["achievements_and_language"].missing_or_weak


class _FakeAtsGroqSdk:
    """Mock Groq SDK supporting both resume parsing and ATS qualitative feedback."""

    def __init__(
        self,
        *,
        parse_payload: dict,
        ats_payload: dict | str | None = None,
        ats_error: Exception | None = None,
    ) -> None:
        self.ats_calls = 0
        self._parse_payload = parse_payload
        self._ats_payload = ats_payload or {
            "strengths": ["Clear project descriptions with measurable latency gains."],
            "areas_for_improvement": ["Consider adding a short professional summary."],
            "actionable_recommendations": [
                "Lead each project description with the primary problem solved."
            ],
        }
        self._ats_error = ats_error

        outer = self

        class _Completions:
            def create(self, **kwargs):
                system_text = kwargs["messages"][0]["content"]
                if "ATS resume coach" in system_text:
                    outer.ats_calls += 1
                    if outer._ats_error is not None:
                        raise outer._ats_error
                    content = (
                        outer._ats_payload
                        if isinstance(outer._ats_payload, str)
                        else json.dumps(outer._ats_payload)
                    )
                else:
                    content = json.dumps(outer._parse_payload)
                return SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
                )

        self.chat = SimpleNamespace(completions=_Completions())


def _default_parsed_payload() -> dict:
    return {
        "personal_info": {
            "name": "Devika Sen",
            "email": "devika@example.com",
            "phone": "9876543210",
            "location": "Hyderabad",
            "professional_summary": None,
        },
        "skills": {
            "general_skills": ["Problem Solving"],
            "programming_languages": ["Python", "JavaScript"],
            "frameworks_and_tools": ["FastAPI", "React", "Git"],
        },
        "education": [
            {
                "institution": "IIIT Hyderabad",
                "degree": "B.Tech",
                "field_of_study": "ECE",
                "start_year": "2022",
                "end_year": "2026",
                "grade_or_cgpa": None,
            }
        ],
        "work_experience": [],
        "projects": [
            {
                "project_name": "ResuMate",
                "description": "Built FastAPI backend and optimized PDF parsing by 40% for 100+ users.",
                "technologies_used": ["Python", "FastAPI"],
            }
        ],
        "certifications": [],
    }


def test_ats_endpoint_returns_objective_score_and_cached_ai_feedback(caplog) -> None:
    """POST /api/resume/{session_id}/ats returns deterministic score, AI feedback, and caches per session."""
    sdk = _FakeAtsGroqSdk(parse_payload=_default_parsed_payload())
    app = create_app()
    app.dependency_overrides[get_groq_client_factory] = lambda: (
        lambda: GroqClient(api_key="test-key", model="test-model", sdk_client=sdk)
    )

    pdf_bytes = _build_pdf(_sample_multiline_text(150))
    with caplog.at_level(logging.INFO):
        with TestClient(app) as client:
            upload_resp = client.post(
                "/api/resume/upload",
                files={"file": ("devika.pdf", pdf_bytes, "application/pdf")},
            )
            session_id = upload_resp.json()["session_id"]

            ats_resp_1 = client.post(f"/api/resume/{session_id}/ats")
            ats_resp_2 = client.post(f"/api/resume/{session_id}/ats")
            ats_resp_refresh = client.post(f"/api/resume/{session_id}/ats?refresh=true")

    assert ats_resp_1.status_code == 200
    body = ats_resp_1.json()
    assert body["session_id"] == session_id
    assert body["label"] == "ATS Compatibility Score"
    assert "does not guarantee" in body["disclaimer"].lower()
    assert 0 <= body["overall_score"] <= 100
    assert len(body["objective_analysis"]["categories"]) == 8
    assert body["ai_feedback_status"] == "available"
    assert body["ai_feedback_notice"] is None
    assert body["ai_feedback"]["strengths"] == [
        "Clear project descriptions with measurable latency gains."
    ]

    # Second call used cached session result; refresh=true invoked Groq again.
    assert ats_resp_2.json() == body
    assert ats_resp_refresh.status_code == 200
    assert sdk.ats_calls == 2
    assert "devika@example.com" not in caplog.text


def test_ats_endpoint_falls_back_gracefully_when_groq_fails() -> None:
    """If Groq rate-limits, times out, or returns bad JSON, deterministic analysis still succeeds (200)."""
    rate_error = groq.RateLimitError(
        "Rate limit exceeded",
        response=_make_httpx_response(429),
        body=None,
    )
    for fake_sdk in (
        _FakeAtsGroqSdk(parse_payload=_default_parsed_payload(), ats_error=rate_error),
        _FakeAtsGroqSdk(parse_payload=_default_parsed_payload(), ats_payload="not-valid-json"),
    ):
        app = create_app()

        def _make_override(sdk):
            def _dependency():
                return lambda: GroqClient(
                    api_key="test-key", model="test-model", sdk_client=sdk
                )

            return _dependency

        app.dependency_overrides[get_groq_client_factory] = _make_override(fake_sdk)

        with TestClient(app) as client:
            session_id = client.post(
                "/api/resume/upload",
                files={"file": ("resume.pdf", _build_pdf(_sample_multiline_text()), "application/pdf")},
            ).json()["session_id"]

            ats_resp = client.post(f"/api/resume/{session_id}/ats")

        assert ats_resp.status_code == 200
        body = ats_resp.json()
        assert body["overall_score"] > 0
        assert len(body["objective_analysis"]["categories"]) == 8
        assert body["ai_feedback"] is None
        assert body["ai_feedback_status"] == "unavailable"
        assert body["ai_feedback_notice"] is not None


def test_ats_endpoint_falls_back_when_api_key_is_missing() -> None:
    """Even when GROQ_API_KEY is missing during ATS analysis, objective analysis returns cleanly."""
    app = create_app(settings_override=Settings(groq_api_key="", groq_model="llama-3.3-70b-versatile"))
    store = app.state.session_store
    session = store.create_session(
        filename="local.pdf",
        extracted_text=_sample_multiline_text(150),
        structured_resume=ResumeData.model_validate(_default_parsed_payload()),
        page_count=1,
    )

    with TestClient(app) as client:
        resp = client.post(f"/api/resume/{session.session_id}/ats")

    assert resp.status_code == 200
    body = resp.json()
    assert body["overall_score"] > 0
    assert body["ai_feedback"] is None
    assert body["ai_feedback_status"] == "unavailable"
    assert "deterministic objective checks only" in body["ai_feedback_notice"].lower()


def test_ats_endpoint_returns_404_for_missing_or_deleted_session() -> None:
    """Requesting ATS score for an unknown or deleted session returns HTTP 404."""
    sdk = _FakeAtsGroqSdk(parse_payload=_default_parsed_payload())
    app = create_app()
    app.dependency_overrides[get_groq_client_factory] = lambda: (
        lambda: GroqClient(api_key="test-key", model="test-model", sdk_client=sdk)
    )

    with TestClient(app) as client:
        missing_resp = client.post("/api/resume/unknown-session/ats")
        assert missing_resp.status_code == 404

        session_id = client.post(
            "/api/resume/upload",
            files={"file": ("resume.pdf", _build_pdf(_sample_multiline_text()), "application/pdf")},
        ).json()["session_id"]

        client.delete(f"/api/resume/{session_id}")
        deleted_resp = client.post(f"/api/resume/{session_id}/ats")
        assert deleted_resp.status_code == 404
