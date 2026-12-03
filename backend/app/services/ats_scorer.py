"""Deterministic, explainable ATS Compatibility Score engine (100% Python, zero AI)."""

import re
from typing import Literal

from app.schemas.ats import AtsCategoryScore, AtsObjectiveAnalysis
from app.schemas.resume import ResumeData

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Matches quantified impact metrics (percentages, multipliers, currency, scale counts)
# while avoiding plain calendar years or phone numbers.
METRIC_PATTERNS = [
    re.compile(r"\b\d+(?:\.\d+)?\s*%"),
    re.compile(r"\b\d+(?:\.\d+)?x\b", re.IGNORECASE),
    re.compile(r"[$₹€£]\s?\d+(?:[.,]\d+)?(?:\s?[kKmMbB])?\b"),
    re.compile(
        r"\b\d+\+?\s+(?:users|clients|customers|requests|apis|endpoints|services|"
        r"tests|records|queries|ms|seconds|minutes|hours|days|weeks|months|"
        r"team\s+members|engineers|developers|students|transactions|downloads)\b",
        re.IGNORECASE,
    ),
]

ACTION_VERBS = {
    "accelerated",
    "achieved",
    "architected",
    "automated",
    "built",
    "collaborated",
    "configured",
    "created",
    "delivered",
    "deployed",
    "designed",
    "developed",
    "engineered",
    "enhanced",
    "established",
    "executed",
    "implemented",
    "improved",
    "increased",
    "integrated",
    "launched",
    "led",
    "maintained",
    "managed",
    "mentored",
    "migrated",
    "optimized",
    "orchestrated",
    "organized",
    "reduced",
    "refactored",
    "resolved",
    "scaled",
    "shipped",
    "streamlined",
    "tested",
}


def _clean_text(value: str | None) -> str:
    return (value or "").strip()


def _status_for_score(score: int, max_score: int) -> Literal["strong", "fair", "weak"]:
    pct = round((score / max_score) * 100) if max_score else 0
    if pct >= 75:
        return "strong"
    if pct >= 45:
        return "fair"
    return "weak"


def _make_category(
    *,
    category_id: str,
    name: str,
    score: int,
    max_score: int,
    passed_checks: list[str],
    missing_or_weak: list[str],
    suggestions: list[str],
) -> AtsCategoryScore:
    bounded_score = max(0, min(score, max_score))
    percentage = round((bounded_score / max_score) * 100)
    return AtsCategoryScore(
        id=category_id,
        name=name,
        score=bounded_score,
        max_score=max_score,
        percentage=percentage,
        status=_status_for_score(bounded_score, max_score),
        passed_checks=passed_checks,
        missing_or_weak=missing_or_weak,
        suggestions=suggestions,
    )


def _score_contact_info(resume: ResumeData) -> AtsCategoryScore:
    info = resume.personal_info
    score = 0
    passed: list[str] = []
    missing: list[str] = []
    suggestions: list[str] = []

    if _clean_text(info.name):
        score += 3
        passed.append("Candidate name is clearly identified.")
    else:
        missing.append("Full name missing")
        suggestions.append("Place your full name prominently at the top of the resume.")

    email = _clean_text(info.email)
    if email and EMAIL_REGEX.match(email):
        score += 4
        passed.append("Valid email address format detected.")
    elif email:
        score += 2
        missing.append("Email format may be unclear")
        suggestions.append("Use a standard, plain-text email address format.")
    else:
        missing.append("Email address missing")
        suggestions.append("Include a professional email address in the header.")

    if _clean_text(info.phone):
        score += 3
        passed.append("Phone number is present.")
    else:
        missing.append("Phone number missing")
        suggestions.append("Add a reachable phone number in the contact section.")

    if _clean_text(info.location):
        score += 2
        passed.append("Location is provided.")
    else:
        missing.append("Location missing")
        suggestions.append("Consider adding your city/country (or remote preference) for recruiter filters.")

    return _make_category(
        category_id="contact_info",
        name="Contact Information Completeness",
        score=score,
        max_score=12,
        passed_checks=passed,
        missing_or_weak=missing,
        suggestions=suggestions,
    )


def _score_summary(resume: ResumeData) -> AtsCategoryScore:
    summary = _clean_text(resume.personal_info.professional_summary)
    score = 0
    passed: list[str] = []
    missing: list[str] = []
    suggestions: list[str] = []

    if summary:
        score += 4
        passed.append("Professional summary or objective statement is present.")
        if 40 <= len(summary) <= 800:
            score += 4
            passed.append("Summary length is concise and ATS-friendly.")
        elif len(summary) < 40:
            score += 2
            missing.append("Summary is very brief")
            suggestions.append("Expand your summary slightly (2–3 concise sentences) to highlight your focus and core strengths.")
        else:
            score += 2
            missing.append("Summary is overly long")
            suggestions.append("Trim your summary to 2–4 concise sentences for quick ATS and recruiter scanning.")
    else:
        missing.append("Professional summary missing")
        suggestions.append("Add a short 2–3 sentence summary at the top highlighting your role focus and existing strengths.")

    return _make_category(
        category_id="professional_summary",
        name="Professional Summary Presence",
        score=score,
        max_score=8,
        passed_checks=passed,
        missing_or_weak=missing,
        suggestions=suggestions,
    )


def _score_section_completeness(resume: ResumeData) -> AtsCategoryScore:
    info = resume.personal_info
    skills = resume.skills
    has_contact = bool(_clean_text(info.name) or _clean_text(info.email))
    has_skills = bool(
        skills.general_skills or skills.programming_languages or skills.frameworks_and_tools
    )
    has_education = bool(resume.education)
    has_practical = bool(resume.work_experience or resume.projects)
    has_summary_or_certs = bool(_clean_text(info.professional_summary) or resume.certifications)

    score = 0
    passed: list[str] = []
    missing: list[str] = []
    suggestions: list[str] = []

    if has_contact:
        score += 3
        passed.append("Header/contact section present.")
    else:
        missing.append("Contact header")

    if has_skills:
        score += 3
        passed.append("Skills section present.")
    else:
        missing.append("Skills section")
        suggestions.append("Add a dedicated Skills section with relevant tools and technologies you already know.")

    if has_education:
        score += 3
        passed.append("Education section present.")
    else:
        missing.append("Education section")
        suggestions.append("Include an Education section with your degree or coursework details.")

    # Practical background counts work experience OR projects fairly (fresher-friendly).
    if has_practical:
        score += 4
        if resume.work_experience and resume.projects:
            passed.append("Both work experience and projects sections are present.")
        elif resume.projects:
            passed.append("Projects section provides practical experience.")
        else:
            passed.append("Work experience section is present.")
    else:
        missing.append("Work experience or projects")
        suggestions.append("Include work experience, internships, or academic/personal projects you have worked on.")

    if has_summary_or_certs:
        score += 2
        passed.append("Summary or optional certifications round out resume structure.")
    else:
        missing.append("Summary statement")
        suggestions.append("Adding a concise summary helps frame the rest of your resume sections.")

    return _make_category(
        category_id="section_completeness",
        name="Resume Section Completeness",
        score=score,
        max_score=15,
        passed_checks=passed,
        missing_or_weak=missing,
        suggestions=suggestions,
    )


def _score_skills(resume: ResumeData) -> AtsCategoryScore:
    skills = resume.skills
    categories_populated = sum(
        1
        for group in (
            skills.programming_languages,
            skills.frameworks_and_tools,
            skills.general_skills,
        )
        if any(_clean_text(item) for item in group)
    )
    unique_skills = {
        _clean_text(item).lower()
        for group in (
            skills.programming_languages,
            skills.frameworks_and_tools,
            skills.general_skills,
        )
        for item in group
        if _clean_text(item)
    }
    count = len(unique_skills)

    score = 0
    passed: list[str] = []
    missing: list[str] = []
    suggestions: list[str] = []

    if count >= 1:
        score += 4
        passed.append(f"{count} unique skill(s) extracted.")
    else:
        missing.append("No skills extracted")
        suggestions.append("List your genuine technical and domain skills clearly under a dedicated Skills heading.")

    if count >= 5:
        score += 4
        passed.append("Good baseline breadth of skills (5+).")
    elif count >= 1:
        missing.append("Limited skill keyword count")
        suggestions.append("Ensure all relevant tools, languages, and methods you have used are explicitly listed.")

    if count >= 8:
        score += 4
        passed.append("Strong keyword coverage for ATS skill matching (8+).")

    if categories_populated >= 2:
        score += 3
        passed.append("Skills span multiple categories (languages, tools, or general skills).")
    elif count > 0:
        missing.append("Skills grouped into a single category")
        suggestions.append("Organize skills into clear sub-groups (e.g., Languages, Frameworks & Tools) for easier scanning.")

    return _make_category(
        category_id="skills_completeness",
        name="Skills Section Completeness",
        score=score,
        max_score=15,
        passed_checks=passed,
        missing_or_weak=missing,
        suggestions=suggestions,
    )


def _score_experience_and_projects(resume: ResumeData) -> AtsCategoryScore:
    jobs = resume.work_experience
    projects = resume.projects
    total_entries = len(jobs) + len(projects)

    score = 0
    passed: list[str] = []
    missing: list[str] = []
    suggestions: list[str] = []

    if total_entries == 0:
        missing.append("No work experience or project entries found")
        suggestions.append(
            "Add descriptions of internships, jobs, or academic/personal projects you have completed."
        )
        return _make_category(
            category_id="experience_and_projects",
            name="Work Experience & Project Descriptions",
            score=0,
            max_score=20,
            passed_checks=passed,
            missing_or_weak=missing,
            suggestions=suggestions,
        )

    score += 5
    if jobs and projects:
        passed.append(f"{len(jobs)} work experience and {len(projects)} project entry(ies) found.")
    elif projects:
        passed.append(f"{len(projects)} project entry(ies) provide practical evidence (fresher-friendly).")
    else:
        passed.append(f"{len(jobs)} work experience entry(ies) found.")

    if total_entries >= 2:
        score += 5
        passed.append("Multiple practical entries demonstrate breadth of hands-on work.")
    else:
        missing.append("Only one practical entry listed")
        suggestions.append("If you have additional relevant projects, coursework, or roles, include them with brief descriptions.")

    # Depth check across whichever entries exist (jobs and/or projects).
    detailed_entries = 0
    metadata_complete_entries = 0

    for job in jobs:
        clean_bullets = [b for b in job.responsibilities if _clean_text(b)]
        if len(clean_bullets) >= 2 or (clean_bullets and len(" ".join(clean_bullets)) >= 60):
            detailed_entries += 1
        if _clean_text(job.job_title) and _clean_text(job.company) and _clean_text(job.employment_dates):
            metadata_complete_entries += 1

    for project in projects:
        desc = _clean_text(project.description)
        if len(desc) >= 40:
            detailed_entries += 1
        if _clean_text(project.project_name) and any(_clean_text(t) for t in project.technologies_used):
            metadata_complete_entries += 1

    if detailed_entries == total_entries:
        score += 6
        passed.append("All experience/project entries include substantive descriptions or bullet points.")
    elif detailed_entries > 0:
        score += 3
        missing.append("Some entries have brief or missing descriptions")
        suggestions.append("Add 2–3 clear bullet points or a concise summary for each role or project explaining what you built and why.")
    else:
        missing.append("Descriptions and responsibilities are too sparse")
        suggestions.append("Describe your actual tasks, implementation details, and outcomes under each project or role.")

    if metadata_complete_entries == total_entries:
        score += 4
        passed.append("Role dates/titles and project tech stacks are clearly specified.")
    elif metadata_complete_entries > 0:
        score += 2
        missing.append("Some entries lack dates, titles, or technology tags")
        suggestions.append("Make sure each job lists title, organization, and dates, and each project lists technologies used.")
    else:
        missing.append("Missing dates, role titles, or project technologies")
        suggestions.append("Add clear titles/dates for roles and technologies used for projects.")

    return _make_category(
        category_id="experience_and_projects",
        name="Work Experience & Project Descriptions",
        score=score,
        max_score=20,
        passed_checks=passed,
        missing_or_weak=missing,
        suggestions=suggestions,
    )


def _score_education_and_certs(resume: ResumeData) -> AtsCategoryScore:
    education = resume.education
    certs = resume.certifications

    score = 0
    passed: list[str] = []
    missing: list[str] = []
    suggestions: list[str] = []

    if education:
        score += 4
        passed.append(f"{len(education)} education entry(ies) included.")

        has_core_edu = any(
            _clean_text(item.institution) and (_clean_text(item.degree) or _clean_text(item.field_of_study))
            for item in education
        )
        if has_core_edu:
            score += 3
            passed.append("Institution and degree/field of study are clearly stated.")
        else:
            missing.append("Incomplete institution or degree details")
            suggestions.append("Include both the institution name and degree/field of study in your Education section.")

        has_edu_dates = any(
            _clean_text(item.start_year) or _clean_text(item.end_year)
            for item in education
        )
        if has_edu_dates:
            score += 3
            passed.append("Education timeline (start/graduation year) is provided.")
        elif certs:
            score += 3
            passed.append("Certifications complement the education section.")
        else:
            missing.append("Education dates missing")
            suggestions.append("Add your graduation year or study period (e.g., 2022 – 2026) to your Education entry.")
    else:
        missing.append("Education section missing")
        suggestions.append("Include your academic background (institution, degree, and dates).")
        if certs:
            score += 3
            passed.append(f"{len(certs)} certification(s) listed.")

    # Certifications are strictly optional: acknowledge positively if present, never penalize if absent.
    if certs and education:
        passed.append(f"{len(certs)} optional certification(s) included.")

    return _make_category(
        category_id="education_and_certifications",
        name="Education & Certifications",
        score=score,
        max_score=10,
        passed_checks=passed,
        missing_or_weak=missing,
        suggestions=suggestions,
    )


def _score_formatting_quality(extracted_text: str, page_count: int) -> AtsCategoryScore:
    words = extracted_text.split()
    word_count = len(words)
    lines = [line.strip() for line in extracted_text.splitlines() if line.strip()]
    replacement_chars = extracted_text.count("\ufffd")

    score = 0
    passed: list[str] = []
    missing: list[str] = []
    suggestions: list[str] = []

    if 120 <= word_count <= 1200:
        score += 4
        passed.append(f"Extracted word count ({word_count} words) is well-balanced for ATS.")
    elif 60 <= word_count < 120 or 1200 < word_count <= 1800:
        score += 2
        if word_count < 120:
            missing.append(f"Low word count ({word_count} words)")
            suggestions.append("Your resume text is quite short; expand project or role details where truthful.")
        else:
            missing.append(f"High word count ({word_count} words)")
            suggestions.append("Consider tightening verbose phrasing to keep the resume concise and scannable.")
    else:
        missing.append(f"Word count ({word_count} words) is outside typical ATS range")
        suggestions.append("Aim for concise, well-paced content (typically 250–900 words for a 1–2 page resume).")

    if 1 <= page_count <= 2:
        score += 2
        passed.append(f"Page count ({page_count} page(s)) fits standard ATS expectations.")
    elif page_count == 3:
        score += 1
        missing.append("Resume spans 3 pages")
        suggestions.append("Condensing to 1–2 pages often improves recruiter and ATS readability.")
    else:
        missing.append(f"Resume spans {page_count} pages")
        suggestions.append("Try condensing older or redundant details to 1–2 pages.")

    if len(lines) >= 8:
        score += 2
        passed.append("Text extracts cleanly across structured lines and headings.")
    else:
        missing.append("Minimal line breaks in extracted text")
        suggestions.append("Use clear section headings and bullet points rather than dense blocks or multi-column tables.")

    if replacement_chars == 0:
        score += 2
        passed.append("No unreadable/garbled font encoding artifacts detected.")
    else:
        missing.append("Garbled characters detected during PDF extraction")
        suggestions.append("Export the PDF using standard selectable fonts to avoid ATS character-decoding issues.")

    return _make_category(
        category_id="formatting_quality",
        name="Formatting & Text-Extraction Quality",
        score=score,
        max_score=10,
        passed_checks=passed,
        missing_or_weak=missing,
        suggestions=suggestions,
    )


def _score_achievements_and_language(
    resume: ResumeData,
    extracted_text: str,
) -> AtsCategoryScore:
    snippets: list[str] = []
    for job in resume.work_experience:
        snippets.extend(b for b in job.responsibilities if _clean_text(b))
    for project in resume.projects:
        if _clean_text(project.description):
            snippets.append(_clean_text(project.description))

    text_for_analysis = "\n".join(snippets) if snippets else extracted_text

    metric_hits = 0
    for pattern in METRIC_PATTERNS:
        metric_hits += len(pattern.findall(text_for_analysis))

    tokens = re.findall(r"[a-zA-Z]+", text_for_analysis.lower())
    matched_verbs = {token for token in tokens if token in ACTION_VERBS}

    score = 0
    passed: list[str] = []
    missing: list[str] = []
    suggestions: list[str] = []

    if metric_hits >= 3:
        score += 5
        passed.append(f"Strong use of measurable outcomes ({metric_hits} metric indicators detected).")
    elif metric_hits >= 1:
        score += 3
        passed.append(f"Some measurable outcomes found ({metric_hits} metric indicator(s)).")
        suggestions.append("Where accurate, quantify additional results (e.g., latency reduced, users served, test coverage, or scale).")
    else:
        missing.append("No quantified metrics detected")
        suggestions.append("Add truthful, measurable outcomes (such as percentages, timings, or user/scale counts) to your existing work or projects.")

    if len(matched_verbs) >= 4:
        score += 5
        passed.append(f"Strong action-oriented phrasing ({len(matched_verbs)} distinct action verbs detected).")
    elif len(matched_verbs) >= 1:
        score += 3
        passed.append(f"Action verbs used ({len(matched_verbs)} detected), with room to vary phrasing.")
        suggestions.append("Start bullet points with specific action verbs (e.g., Built, Designed, Implemented, Optimized).")
    else:
        missing.append("Few action-oriented verbs detected")
        suggestions.append("Begin bullet points with strong action verbs describing what you built, improved, or delivered.")

    return _make_category(
        category_id="achievements_and_language",
        name="Measurable Achievements & Action Language",
        score=score,
        max_score=10,
        passed_checks=passed,
        missing_or_weak=missing,
        suggestions=suggestions,
    )


def score_band_for(overall_score: int) -> Literal["Strong", "Good", "Needs Improvement"]:
    """Map numeric 0-100 score to a human-readable compatibility band."""
    if overall_score >= 75:
        return "Strong"
    if overall_score >= 50:
        return "Good"
    return "Needs Improvement"


def compute_objective_ats_analysis(
    *,
    structured_resume: ResumeData,
    extracted_text: str,
    page_count: int = 1,
) -> tuple[int, Literal["Strong", "Good", "Needs Improvement"], AtsObjectiveAnalysis]:
    """Run all deterministic ATS checks and return overall score, band, and breakdown."""
    categories = [
        _score_contact_info(structured_resume),
        _score_summary(structured_resume),
        _score_section_completeness(structured_resume),
        _score_skills(structured_resume),
        _score_experience_and_projects(structured_resume),
        _score_education_and_certs(structured_resume),
        _score_formatting_quality(extracted_text, page_count),
        _score_achievements_and_language(structured_resume, extracted_text),
    ]

    overall_score = sum(cat.score for cat in categories)
    score_band = score_band_for(overall_score)

    strengths: list[str] = []
    missing_or_weak: list[str] = []
    recommendations: list[str] = []
    seen_recommendations: set[str] = set()

    for cat in categories:
        if cat.status == "strong" and cat.passed_checks:
            strengths.append(f"{cat.name}: {cat.passed_checks[0]}")
        if cat.status in {"weak", "fair"} and cat.missing_or_weak:
            missing_or_weak.append(f"{cat.name}: {', '.join(cat.missing_or_weak)}")
        for rec in cat.suggestions:
            if rec not in seen_recommendations:
                seen_recommendations.add(rec)
                recommendations.append(rec)

    objective_analysis = AtsObjectiveAnalysis(
        categories=categories,
        strengths=strengths,
        missing_or_weak_sections=missing_or_weak,
        recommendations=recommendations,
    )
    return overall_score, score_band, objective_analysis
