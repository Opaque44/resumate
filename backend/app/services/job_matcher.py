"""Deterministic, explainable Job Description Matching engine (100% Python)."""

import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from app.schemas.job_match import (
    JobMatchCategoryScore,
    KeywordAnalysis,
    MatchedSkillItem,
    MissingSkillItem,
    PartialSkillMatchItem,
    RequirementComparison,
    SkillGroupSummary,
    SkillsComparison,
)
from app.schemas.resume import ResumeData

# --- 1. Skill Taxonomy (Boundary-safe, zero Java<->JavaScript confusion) ---

@dataclass(frozen=True)
class _SkillDef:
    canonical: str
    group: str
    aliases: tuple[str, ...]


SKILL_DEFINITIONS: tuple[_SkillDef, ...] = (
    # Programming Languages
    _SkillDef("Python", "Programming Languages", ("python", "python3")),
    _SkillDef("Java", "Programming Languages", ("java",)),
    _SkillDef("JavaScript", "Programming Languages", ("javascript", "js", "ecmascript")),
    _SkillDef("TypeScript", "Programming Languages", ("typescript", "ts")),
    _SkillDef("SQL", "Programming Languages", ("sql",)),
    _SkillDef("C++", "Programming Languages", ("c++",)),
    _SkillDef("C#", "Programming Languages", ("c#", "csharp")),
    _SkillDef("Go", "Programming Languages", ("golang",)),
    _SkillDef("Rust", "Programming Languages", ("rust",)),
    _SkillDef("HTML", "Programming Languages", ("html", "html5")),
    _SkillDef("CSS", "Programming Languages", ("css", "css3")),
    # Frameworks & Libraries
    _SkillDef("FastAPI", "Frameworks & Libraries", ("fastapi", "fast api")),
    _SkillDef("Django", "Frameworks & Libraries", ("django",)),
    _SkillDef("Flask", "Frameworks & Libraries", ("flask",)),
    _SkillDef("React", "Frameworks & Libraries", ("react", "reactjs", "react.js")),
    _SkillDef("Next.js", "Frameworks & Libraries", ("next.js", "nextjs")),
    _SkillDef("Node.js", "Frameworks & Libraries", ("node.js", "nodejs")),
    _SkillDef("Express", "Frameworks & Libraries", ("express", "express.js", "expressjs")),
    _SkillDef("Spring Boot", "Frameworks & Libraries", ("spring boot", "springboot")),
    _SkillDef("Tailwind CSS", "Frameworks & Libraries", ("tailwind", "tailwindcss", "tailwind css")),
    _SkillDef("Pandas", "Frameworks & Libraries", ("pandas",)),
    _SkillDef("NumPy", "Frameworks & Libraries", ("numpy",)),
    _SkillDef("PyTorch", "Frameworks & Libraries", ("pytorch",)),
    _SkillDef("TensorFlow", "Frameworks & Libraries", ("tensorflow",)),
    _SkillDef("Scikit-learn", "Frameworks & Libraries", ("scikit-learn", "sklearn")),
    # Databases & Storage
    _SkillDef("PostgreSQL", "Databases & Storage", ("postgresql", "postgres")),
    _SkillDef("MySQL", "Databases & Storage", ("mysql",)),
    _SkillDef("SQLite", "Databases & Storage", ("sqlite",)),
    _SkillDef("MongoDB", "Databases & Storage", ("mongodb", "mongo")),
    _SkillDef("Redis", "Databases & Storage", ("redis",)),
    _SkillDef("NoSQL", "Databases & Storage", ("nosql",)),
    # Cloud, DevOps & Tools
    _SkillDef("Docker", "Cloud, DevOps & Tools", ("docker",)),
    _SkillDef("Kubernetes", "Cloud, DevOps & Tools", ("kubernetes", "k8s")),
    _SkillDef("Git", "Cloud, DevOps & Tools", ("git",)),
    _SkillDef("GitHub Actions", "Cloud, DevOps & Tools", ("github actions",)),
    _SkillDef("CI/CD", "Cloud, DevOps & Tools", ("ci/cd", "ci cd")),
    _SkillDef("AWS", "Cloud, DevOps & Tools", ("aws", "amazon web services")),
    _SkillDef("GCP", "Cloud, DevOps & Tools", ("gcp", "google cloud")),
    _SkillDef("Azure", "Cloud, DevOps & Tools", ("azure",)),
    _SkillDef("Linux", "Cloud, DevOps & Tools", ("linux",)),
    # APIs, Architecture & Testing
    _SkillDef("REST APIs", "APIs, Architecture & Testing", ("rest api", "rest apis", "restful", "restful api", "restful apis")),
    _SkillDef("GraphQL", "APIs, Architecture & Testing", ("graphql",)),
    _SkillDef("Pytest", "APIs, Architecture & Testing", ("pytest",)),
    _SkillDef("Unit Testing", "APIs, Architecture & Testing", ("unit testing", "unit tests")),
    _SkillDef("Microservices", "APIs, Architecture & Testing", ("microservices", "microservice")),
    _SkillDef("Machine Learning", "APIs, Architecture & Testing", ("machine learning",)),
)

SKILL_BY_NAME: dict[str, _SkillDef] = {item.canonical: item for item in SKILL_DEFINITIONS}

# Strictly conservative related-skill mapping (never Java <-> JavaScript,
# never Docker <-> Kubernetes, never Git -> GitHub Actions, never GraphQL -> REST APIs).
RELATED_SKILLS: dict[str, set[str]] = {
    "PostgreSQL": {"SQL"},
    "MySQL": {"SQL"},
    "SQLite": {"SQL"},
    "SQL": {"PostgreSQL", "MySQL", "SQLite"},
    "REST APIs": {"FastAPI", "Django", "Flask", "Express", "Spring Boot"},
    "FastAPI": {"REST APIs"},
    "Django": {"REST APIs"},
    "Flask": {"REST APIs"},
    "Express": {"REST APIs"},
    "Spring Boot": {"REST APIs"},
    "TypeScript": {"JavaScript"},
    "JavaScript": {"TypeScript"},
    "CI/CD": {"GitHub Actions"},
    "GitHub Actions": {"CI/CD"},
    "MongoDB": {"NoSQL"},
    "NoSQL": {"MongoDB"},
    "Pytest": {"Unit Testing"},
    "Unit Testing": {"Pytest"},
    "React": {"Next.js"},
}

ALL_SKILL_STOP_TOKENS: set[str] = {
    token
    for skill_def in SKILL_DEFINITIONS
    for alias in skill_def.aliases
    for token in re.findall(r"[a-z0-9]+", alias.lower())
}

PREFERRED_MARKERS = (
    "preferred",
    "nice to have",
    "nice-to-have",
    "good to have",
    "bonus",
    "plus",
    "optional",
    "desired",
    "advantage",
)

REQUIRED_MARKERS = (
    "required",
    "requirements",
    "must have",
    "must-have",
    "qualifications",
    "responsibilities",
    "what you'll do",
    "core skills",
)

# Meaningful non-skill role/domain keywords for Keyword Coverage (excludes skill names).
DOMAIN_KEYWORD_STOPWORDS = {
    "about", "ability", "able", "across", "additional", "all", "also", "and", "any",
    "applicant", "apply", "are", "as", "at", "bachelor", "bachelors", "be", "benefits", "best", "both",
    "build", "building", "but", "by", "can", "candidate", "candidates", "company",
    "competitive", "computer", "degree", "demonstrated", "description", "desired",
    "develop", "developer", "developing", "development", "different", "doctorate", "dynamic",
    "education", "engineer", "engineering", "equal", "equivalent", "etc",
    "excellent", "experience", "experienced", "familiar", "familiarity", "fast",
    "field", "for", "from", "full", "good", "graduate", "great", "have", "having",
    "help", "high", "hiring", "ideal", "include", "includes", "including", "into", "job", "junior",
    "knowledge", "learn", "learning", "level", "like", "looking", "make", "master", "masters", "may",
    "minimum", "more", "must", "need", "new", "nice", "not", "opportunity",
    "optional", "or", "other", "our", "out", "over", "paced", "part", "people",
    "plus", "position", "preferred", "problem", "problems", "proficiency",
    "proficient", "qualified", "qualifications", "related", "relevant", "require",
    "required", "requirements", "responsibilities", "responsible", "role", "roles",
    "salary", "science", "seeking", "senior", "should", "similar", "skill",
    "skills", "software", "solid", "solving", "some", "strong", "student", "such",
    "support", "systems", "team", "teams", "tech", "technical", "technologies",
    "technology", "than", "that", "the", "their", "them", "this", "through", "time",
    "title", "to", "tools", "under", "understanding", "use", "used", "using",
    "various", "very", "want", "we", "well", "what", "when", "where", "which",
    "who", "will", "with", "work", "working", "write", "writing", "written",
    "year", "years", "you", "your",
}

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def compute_job_match_cache_key(
    *,
    job_title: str | None,
    company_name: str | None,
    job_description: str,
) -> str:
    """Compute a deterministic SHA-256 key so any JD edit invalidates cached matches."""
    normalized = "|".join(
        [
            (job_title or "").strip().lower(),
            (company_name or "").strip().lower(),
            re.sub(r"\s+", " ", job_description.strip().lower()),
        ]
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _alias_pattern(alias: str) -> re.Pattern[str]:
    escaped = re.escape(alias.lower())
    return re.compile(rf"(?<![a-z0-9_+#]){escaped}(?![a-z0-9_+#])", re.IGNORECASE)


def _find_skills_in_text(text: str) -> set[str]:
    """Identify canonical skills using longest-alias-first span masking to avoid substring collisions."""
    alias_entries = sorted(
        (
            (alias, skill_def.canonical)
            for skill_def in SKILL_DEFINITIONS
            for alias in skill_def.aliases
        ),
        key=lambda item: len(item[0]),
        reverse=True,
    )
    remaining = text
    found: set[str] = set()
    for alias, canonical in alias_entries:
        pattern = _alias_pattern(alias)
        if pattern.search(remaining):
            found.add(canonical)
            remaining = pattern.sub(lambda m: " " * len(m.group(0)), remaining)
    return found


def _collect_resume_skills(
    resume: ResumeData,
    extracted_text: str,
) -> tuple[dict[str, str], set[str]]:
    """Return {canonical_skill: evidence_source} and raw skill names from resume."""
    evidence: dict[str, str] = {}

    structured_sources = [
        ("Skills (Programming Languages)", resume.skills.programming_languages),
        ("Skills (Frameworks & Tools)", resume.skills.frameworks_and_tools),
        ("Skills (General)", resume.skills.general_skills),
    ]
    for source_label, items in structured_sources:
        joined = " , ".join(items)
        for skill in _find_skills_in_text(joined):
            evidence.setdefault(skill, source_label)

    for project in resume.projects:
        proj_text = f"{project.project_name or ''} {project.description or ''} {' '.join(project.technologies_used)}"
        for skill in _find_skills_in_text(proj_text):
            evidence.setdefault(skill, f"Project: {project.project_name or 'Unnamed'}")

    for job in resume.work_experience:
        job_text = f"{job.job_title or ''} {' '.join(job.responsibilities)}"
        for skill in _find_skills_in_text(job_text):
            evidence.setdefault(skill, f"Experience: {job.job_title or job.company or 'Role'}")

    for skill in _find_skills_in_text(extracted_text):
        evidence.setdefault(skill, "Resume text")

    return evidence, set(evidence.keys())


def _extract_jd_skills_with_priority(
    job_description: str,
) -> dict[str, Literal["required", "preferred"]]:
    """Identify skills in the JD and classify each as required or preferred."""
    priorities: dict[str, Literal["required", "preferred"]] = {}
    section_mode: Literal["required", "preferred"] = "required"

    lines = [line.strip() for line in job_description.splitlines() if line.strip()]
    for line in lines:
        lower_line = line.lower()

        if any(marker in lower_line for marker in REQUIRED_MARKERS) and len(line) < 90:
            section_mode = "required"
        elif any(marker in lower_line for marker in PREFERRED_MARKERS) and len(line) < 90:
            section_mode = "preferred"

        # Split sentences/clauses to catch inline "(nice to have)" or "Preferred: ..."
        clauses = re.split(r"[.;]", line)
        for clause in clauses:
            clause_lower = clause.lower().strip()
            if not clause_lower:
                continue

            clause_priority: Literal["required", "preferred"] = section_mode
            if any(marker in clause_lower for marker in PREFERRED_MARKERS):
                clause_priority = "preferred"
            elif any(marker in clause_lower for marker in REQUIRED_MARKERS):
                clause_priority = "required"

            for skill in _find_skills_in_text(clause):
                existing = priorities.get(skill)
                if existing == "required":
                    continue
                priorities[skill] = clause_priority

    return priorities


def _evaluate_skills(
    *,
    jd_skill_priorities: dict[str, Literal["required", "preferred"]],
    resume_skill_evidence: dict[str, str],
    resume_skills: set[str],
) -> tuple[int, SkillsComparison, str]:
    exact_matches: list[MatchedSkillItem] = []
    partial_matches: list[PartialSkillMatchItem] = []
    missing_skills: list[MissingSkillItem] = []
    grouped: dict[str, SkillGroupSummary] = {}

    total_weight = 0.0
    earned_weight = 0.0

    def _group_bucket(group_name: str) -> SkillGroupSummary:
        if group_name not in grouped:
            grouped[group_name] = SkillGroupSummary(group_name=group_name)
        return grouped[group_name]

    for jd_skill, priority in sorted(
        jd_skill_priorities.items(),
        key=lambda item: (0 if item[1] == "required" else 1, item[0]),
    ):
        skill_def = SKILL_BY_NAME[jd_skill]
        weight = 2.0 if priority == "required" else 1.0
        total_weight += weight
        bucket = _group_bucket(skill_def.group)

        if jd_skill in resume_skills:
            earned_weight += weight
            exact_matches.append(
                MatchedSkillItem(
                    skill=jd_skill,
                    category=skill_def.group,
                    priority=priority,
                    evidence=resume_skill_evidence[jd_skill],
                )
            )
            bucket.matched.append(jd_skill)
            continue

        # Conservative related-skill check (never claims exact possession).
        related_candidates = sorted(RELATED_SKILLS.get(jd_skill, set()) & resume_skills)
        if related_candidates:
            related_skill = related_candidates[0]
            earned_weight += 0.5 * weight
            partial_matches.append(
                PartialSkillMatchItem(
                    jd_skill=jd_skill,
                    resume_skill=related_skill,
                    category=skill_def.group,
                    priority=priority,
                    reason=(
                        f"JD asks for {jd_skill}; resume lists {related_skill} "
                        f"(related technology, not equivalent — {jd_skill} is not explicitly confirmed)."
                    ),
                )
            )
            bucket.partial.append(f"{jd_skill} (related: {related_skill})")
            continue

        missing_skills.append(
            MissingSkillItem(
                skill=jd_skill,
                category=skill_def.group,
                priority=priority,
            )
        )
        bucket.missing.append(jd_skill)

    if total_weight == 0:
        score = 32  # Neutral baseline when JD lists no identifiable technical skills
        summary = "No specific technical skills from the normalized skill catalog were detected in this job description; awarded neutral baseline."
    else:
        score = round((earned_weight / total_weight) * 45)
        req_missing = sum(1 for m in missing_skills if m.priority == "required")
        pref_missing = sum(1 for m in missing_skills if m.priority == "preferred")
        summary = (
            f"{len(exact_matches)} exact match(es), {len(partial_matches)} conservative partial match(es), "
            f"{req_missing} required missing, and {pref_missing} preferred missing "
            f"(required skills carry 2x weight)."
        )

    comparison = SkillsComparison(
        exact_matches=exact_matches,
        partial_matches=partial_matches,
        missing_skills=missing_skills,
        skill_groups=list(grouped.values()),
    )
    return score, comparison, summary


def _evaluate_keywords(
    *,
    job_description: str,
    resume_text: str,
    resume: ResumeData,
) -> tuple[int, KeywordAnalysis]:
    """Extract non-skill role/responsibility keywords from the JD to avoid double-counting."""
    tokens = re.findall(r"[a-zA-Z][a-zA-Z-]{2,}", job_description.lower())
    freq: dict[str, int] = {}

    for token in tokens:
        cleaned = token.strip("-")
        if len(cleaned) < 4:
            continue
        if cleaned in DOMAIN_KEYWORD_STOPWORDS or cleaned in ALL_SKILL_STOP_TOKENS:
            continue
        freq[cleaned] = freq.get(cleaned, 0) + 1

    # Prioritize repeated meaningful terms, then order of appearance, up to 15 keywords.
    ranked = sorted(freq.items(), key=lambda item: (-item[1], tokens.index(item[0])))
    important_keywords = [word for word, _ in ranked[:15]]

    resume_blob = " ".join(
        [
            resume_text,
            resume.personal_info.professional_summary or "",
            " ".join(
                b
                for job in resume.work_experience
                for b in job.responsibilities
            ),
            " ".join(p.description or "" for p in resume.projects),
        ]
    ).lower()

    matched_keywords: list[str] = []
    missing_keywords: list[str] = []

    for kw in important_keywords:
        stem = kw[: max(4, len(kw) - 2)]
        if re.search(rf"\b{re.escape(kw)}\b", resume_blob) or (
            len(stem) >= 5 and re.search(rf"\b{re.escape(stem)}[a-z]*\b", resume_blob)
        ):
            matched_keywords.append(kw)
        else:
            missing_keywords.append(kw)

    if not important_keywords:
        coverage_pct = 100
        score = 15
        note = "No additional non-skill terminology keywords were extracted from the job description."
    else:
        coverage_pct = round((len(matched_keywords) / len(important_keywords)) * 100)
        score = round((len(matched_keywords) / len(important_keywords)) * 15)
        note = (
            "Evaluates role terminology and responsibilities separately from technical skills "
            "to prevent double-counting."
        )

    return score, KeywordAnalysis(
        important_keywords=important_keywords,
        matched_keywords=matched_keywords,
        missing_keywords=missing_keywords,
        coverage_percentage=coverage_pct,
        note=note,
    )


# --- 2. Experience Parsing & Overlap-Safe Interval Merging ---

def _parse_date_point(token: str, *, is_end: bool, now: datetime) -> int | None:
    """Convert a date token like 'May 2024', '2023', or 'Present' to month index."""
    cleaned = token.strip().lower()
    if not cleaned:
        return None
    if any(word in cleaned for word in ("present", "current", "now", "ongoing")):
        return now.year * 12 + now.month

    month_year = re.search(r"([a-z]+)\s+(\d{4})", cleaned)
    if month_year:
        month = MONTH_MAP.get(month_year.group(1))
        year = int(month_year.group(2))
        if month and 1970 <= year <= 2100:
            return year * 12 + month

    slash_date = re.search(r"\b(0?[1-9]|1[0-2])/(\d{4})\b", cleaned)
    if slash_date:
        month = int(slash_date.group(1))
        year = int(slash_date.group(2))
        if 1970 <= year <= 2100:
            return year * 12 + month

    year_only = re.search(r"\b((?:19|20)\d{2})\b", cleaned)
    if year_only:
        year = int(year_only.group(1))
        return year * 12 + (12 if is_end else 1)

    return None


def _parse_date_range_months(
    dates_text: str | None,
    *,
    now: datetime,
) -> tuple[int, int] | None:
    if not dates_text or not dates_text.strip():
        return None
    parts = re.split(r"\s*(?:-|–|—|\bto\b)\s*", dates_text.strip(), maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2:
        start = _parse_date_point(parts[0], is_end=False, now=now)
        end = _parse_date_point(parts[1], is_end=True, now=now)
        if start is not None and end is not None and end >= start:
            return (start, end + 1)
        return None

    single = _parse_date_point(parts[0], is_end=False, now=now)
    if single is not None:
        return (single, single + 1)
    return None


def _merge_intervals_years(intervals: list[tuple[int, int]]) -> float:
    """Merge overlapping [start, end) month intervals so concurrent roles never double-count."""
    if not intervals:
        return 0.0
    sorted_iv = sorted(intervals)
    merged: list[list[int]] = [[sorted_iv[0][0], sorted_iv[0][1]]]
    for start, end in sorted_iv[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    total_months = sum(end - start for start, end in merged)
    return round(total_months / 12.0, 1)


def _evaluate_experience(
    *,
    job_description: str,
    resume: ResumeData,
    now: datetime,
) -> tuple[int, RequirementComparison]:
    jd_lower = job_description.lower()

    years_match = re.search(
        r"\b(\d+)\s*(?:\+|-\s*\d+|to\s*\d+)?\s*years?(?:\s+of)?(?:\s+[a-z/+-]+){0,3}\s+experience\b",
        jd_lower,
    )
    entry_level_match = re.search(
        r"\b(entry[- ]level|fresher|new\s+grad|graduate|0[- ]1\s+years?|0[- ]2\s+years?|internship|intern)\b",
        jd_lower,
    )

    prof_intervals: list[tuple[int, int]] = []
    intern_intervals: list[tuple[int, int]] = []
    prof_roles = 0
    intern_roles = 0
    unparsed_prof_dates = False

    for job in resume.work_experience:
        title_and_dates = f"{job.job_title or ''} {job.employment_dates or ''}".lower()
        is_intern = bool(re.search(r"\b(intern|internship|trainee|co-op)\b", title_and_dates))
        interval = _parse_date_range_months(job.employment_dates, now=now)
        if is_intern:
            intern_roles += 1
            if interval:
                intern_intervals.append(interval)
        else:
            prof_roles += 1
            if interval:
                prof_intervals.append(interval)
            else:
                unparsed_prof_dates = True

    prof_years = _merge_intervals_years(prof_intervals)
    intern_years = _merge_intervals_years(intern_intervals)
    project_count = len(resume.projects)

    evidence_parts: list[str] = []
    if prof_roles:
        if prof_years > 0:
            evidence_parts.append(f"{prof_roles} professional role(s) (~{prof_years} yr(s) non-overlapping)")
        else:
            evidence_parts.append(f"{prof_roles} professional role(s) (dates not determinable)")
    if intern_roles:
        if intern_years > 0:
            evidence_parts.append(f"{intern_roles} internship(s) (~{intern_years} yr(s))")
        else:
            evidence_parts.append(f"{intern_roles} internship(s)")
    if project_count:
        evidence_parts.append(f"{project_count} project(s)")

    resume_evidence = (
        "; ".join(evidence_parts)
        if evidence_parts
        else "No work experience, internships, or projects listed on resume."
    )

    if years_match and int(years_match.group(1)) > 0:
        req_years = int(years_match.group(1))
        jd_req_text = f"{req_years}+ years of experience mentioned in job description"

        if prof_years >= req_years:
            return 25, RequirementComparison(
                status="met",
                jd_requirement=jd_req_text,
                resume_evidence=resume_evidence,
                explanation=(
                    f"Non-overlapping professional employment (~{prof_years} yr(s)) meets the "
                    f"{req_years}+ year requirement."
                ),
            )

        if prof_roles > 0 and unparsed_prof_dates and prof_years < req_years:
            return 15, RequirementComparison(
                status="undetermined",
                jd_requirement=jd_req_text,
                resume_evidence=resume_evidence,
                explanation=(
                    "Professional role(s) are listed, but exact duration could not be confirmed from the provided date text."
                ),
            )

        if prof_years > 0 or intern_roles > 0 or project_count > 0:
            partial_score = 15 if prof_years > 0 else 10
            return partial_score, RequirementComparison(
                status="partial",
                jd_requirement=jd_req_text,
                resume_evidence=resume_evidence,
                explanation=(
                    "Internships and projects demonstrate relevant hands-on evidence, "
                    "but do not automatically equal the requested years of full-time professional employment."
                ),
            )

        return 0, RequirementComparison(
            status="missing",
            jd_requirement=jd_req_text,
            resume_evidence=resume_evidence,
            explanation="No professional employment, internship, or project evidence was found to match the experience requirement.",
        )

    if entry_level_match:
        jd_req_text = "Entry-level / fresher / internship scope mentioned in job description"
        if prof_roles > 0 or intern_roles > 0 or project_count > 0:
            return 25, RequirementComparison(
                status="met",
                jd_requirement=jd_req_text,
                resume_evidence=resume_evidence,
                explanation="Relevant projects, internships, or early-career experience satisfy entry-level expectations.",
            )
        return 0, RequirementComparison(
            status="missing",
            jd_requirement=jd_req_text,
            resume_evidence=resume_evidence,
            explanation="No work experience, internships, or projects are currently listed.",
        )

    # Not specified by JD -> neutral full credit so candidate is never penalized.
    return 25, RequirementComparison(
        status="not_specified",
        jd_requirement="Not specified in job description",
        resume_evidence=resume_evidence,
        explanation="The job description does not state a specific years-of-experience requirement, so no penalty was applied.",
    )


# --- 3. Education Comparison (Equivalent & Higher Degrees Supported) ---

DEGREE_LEVEL_PATTERNS: list[tuple[int, str, re.Pattern[str]]] = [
    (4, "Doctorate / Ph.D.", re.compile(r"\b(ph\.?d\.?|doctorate|doctoral)\b", re.IGNORECASE)),
    (
        3,
        "Master's Degree",
        re.compile(r"\b(master'?s?|m\.?\s?tech|m\.?\s?e\.?|m\.?\s?s\.?|m\.?\s?sc\.?|mca|mba)\b", re.IGNORECASE),
    ),
    (
        2,
        "Bachelor's Degree",
        re.compile(r"\b(bachelor'?s?|b\.?\s?tech|b\.?\s?e\.?|b\.?\s?s\.?|b\.?\s?sc\.?|b\.?\s?a\.?|bca|undergraduate)\b", re.IGNORECASE),
    ),
    (1, "Associate / Diploma", re.compile(r"\b(associate'?s?|diploma)\b", re.IGNORECASE)),
]

CS_TECH_FIELDS = (
    "computer science",
    "software engineering",
    "information technology",
    "computer engineering",
    "data science",
    "artificial intelligence",
    "electronics",
    "ece",
    "cs",
    "it",
)


def _detect_degree_level(text: str) -> tuple[int, str] | None:
    for level, label, pattern in DEGREE_LEVEL_PATTERNS:
        if pattern.search(text):
            return level, label
    return None


def _detect_fields(text: str) -> set[str]:
    lower = text.lower()
    matched = set()
    for field in CS_TECH_FIELDS:
        if re.search(rf"\b{re.escape(field)}\b", lower):
            matched.add(field)
    return matched


def _evaluate_education(
    *,
    job_description: str,
    resume: ResumeData,
) -> tuple[int, RequirementComparison]:
    jd_degree = _detect_degree_level(job_description)
    jd_fields = _detect_fields(job_description)
    jd_mentions_generic_degree = bool(
        re.search(r"\b(degree\s+in|university\s+degree|college\s+degree)\b", job_description, re.IGNORECASE)
    )

    if jd_degree is None and not jd_mentions_generic_degree:
        resume_edu_text = (
            "; ".join(
                " ".join(p for p in (e.degree, e.field_of_study, e.institution) if p)
                for e in resume.education
            )
            or "No education entries listed."
        )
        return 15, RequirementComparison(
            status="not_specified",
            jd_requirement="Not specified in job description",
            resume_evidence=resume_edu_text,
            explanation="No explicit education requirement was found in the job description, so no penalty was applied.",
        )

    req_level, req_label = jd_degree if jd_degree else (2, "College / Bachelor's Degree")
    req_desc = req_label + (f" ({', '.join(sorted(jd_fields))})" if jd_fields else "")

    if not resume.education:
        return 0, RequirementComparison(
            status="missing",
            jd_requirement=req_desc,
            resume_evidence="No education entries found on resume.",
            explanation=f"Job description specifies {req_desc}, but no education section was found on the resume.",
        )

    resume_levels: list[tuple[int, str]] = []
    resume_fields: set[str] = set()
    evidence_items: list[str] = []

    for edu in resume.education:
        combined = " ".join(p for p in (edu.degree, edu.field_of_study, edu.institution) if p)
        if combined:
            evidence_items.append(combined)
        detected = _detect_degree_level(combined)
        if detected:
            resume_levels.append(detected)
        resume_fields.update(_detect_fields(combined))

    resume_evidence = "; ".join(evidence_items) if evidence_items else "Education entry present without degree text."

    if not resume_levels:
        return 9, RequirementComparison(
            status="undetermined",
            jd_requirement=req_desc,
            resume_evidence=resume_evidence,
            explanation="An education entry exists on the resume, but the degree level could not be determined.",
        )

    highest_level, highest_label = max(resume_levels, key=lambda item: item[0])

    if highest_level >= req_level:
        equiv_note = (
            f"Resume qualification ({highest_label}) is higher than or equivalent to {req_label}."
            if highest_level > req_level
            else f"Resume qualification ({highest_label}) meets {req_label}."
        )
        if jd_fields and resume_fields and not (jd_fields & resume_fields):
            # Both are STEM/CS-related if both appear in CS_TECH_FIELDS -> treat as related/met; else partial.
            return 15, RequirementComparison(
                status="met",
                jd_requirement=req_desc,
                resume_evidence=resume_evidence,
                explanation=f"{equiv_note} Related technical field of study is present.",
            )
        if jd_fields and not resume_fields:
            return 11, RequirementComparison(
                status="partial",
                jd_requirement=req_desc,
                resume_evidence=resume_evidence,
                explanation=f"{equiv_note} Field of study was not explicitly confirmed as {', '.join(sorted(jd_fields))}.",
            )
        return 15, RequirementComparison(
            status="met",
            jd_requirement=req_desc,
            resume_evidence=resume_evidence,
            explanation=equiv_note,
        )

    return 7, RequirementComparison(
        status="partial",
        jd_requirement=req_desc,
        resume_evidence=resume_evidence,
        explanation=f"Resume lists {highest_label}, while job description asks for {req_label}.",
    )


def _match_band_for(score: int) -> Literal["Strong Match", "Moderate Match", "Low Match"]:
    if score >= 75:
        return "Strong Match"
    if score >= 50:
        return "Moderate Match"
    return "Low Match"


def compute_job_match(
    *,
    structured_resume: ResumeData,
    extracted_text: str,
    job_description: str,
    now: datetime | None = None,
) -> dict:
    """Run all deterministic job-matching comparisons and return structured results."""
    current_time = now or datetime.now(UTC)

    resume_skill_evidence, resume_skills = _collect_resume_skills(
        structured_resume, extracted_text
    )
    jd_skill_priorities = _extract_jd_skills_with_priority(job_description)

    skills_score, skills_comparison, skills_summary = _evaluate_skills(
        jd_skill_priorities=jd_skill_priorities,
        resume_skill_evidence=resume_skill_evidence,
        resume_skills=resume_skills,
    )
    exp_score, exp_comparison = _evaluate_experience(
        job_description=job_description,
        resume=structured_resume,
        now=current_time,
    )
    edu_score, edu_comparison = _evaluate_education(
        job_description=job_description,
        resume=structured_resume,
    )
    kw_score, keyword_analysis = _evaluate_keywords(
        job_description=job_description,
        resume_text=extracted_text,
        resume=structured_resume,
    )

    overall_score = skills_score + exp_score + edu_score + kw_score

    def _cat_status(score: int, max_score: int, req_status: str | None = None) -> Literal["strong", "partial", "weak", "not_specified"]:
        if req_status == "not_specified":
            return "not_specified"
        pct = round((score / max_score) * 100)
        if pct >= 75:
            return "strong"
        if pct >= 45:
            return "partial"
        return "weak"

    category_scores = [
        JobMatchCategoryScore(
            id="skills_alignment",
            name="Skills Alignment",
            score=skills_score,
            max_score=45,
            percentage=round((skills_score / 45) * 100),
            status=_cat_status(skills_score, 45),
            explanation=skills_summary,
        ),
        JobMatchCategoryScore(
            id="experience_alignment",
            name="Experience Comparison",
            score=exp_score,
            max_score=25,
            percentage=round((exp_score / 25) * 100),
            status=_cat_status(exp_score, 25, exp_comparison.status),
            explanation=exp_comparison.explanation,
        ),
        JobMatchCategoryScore(
            id="education_alignment",
            name="Education Comparison",
            score=edu_score,
            max_score=15,
            percentage=round((edu_score / 15) * 100),
            status=_cat_status(edu_score, 15, edu_comparison.status),
            explanation=edu_comparison.explanation,
        ),
        JobMatchCategoryScore(
            id="keyword_coverage",
            name="JD Keyword Coverage",
            score=kw_score,
            max_score=15,
            percentage=round((kw_score / 15) * 100),
            status=_cat_status(kw_score, 15),
            explanation=(
                f"{len(keyword_analysis.matched_keywords)} of {len(keyword_analysis.important_keywords)} "
                f"additional role/responsibility keywords matched ({keyword_analysis.coverage_percentage}%)."
            ),
        ),
    ]

    suggestions: list[str] = []
    req_missing = [m.skill for m in skills_comparison.missing_skills if m.priority == "required"]
    pref_missing = [m.skill for m in skills_comparison.missing_skills if m.priority == "preferred"]

    if req_missing:
        suggestions.append(
            f"Required skills not confirmed on your resume: {', '.join(req_missing[:5])}. "
            "If you have used any of these in existing projects or coursework, add explicit evidence; otherwise focus on learning or highlighting transferable work honestly."
        )
    if skills_comparison.partial_matches:
        sample = skills_comparison.partial_matches[0]
        suggestions.append(
            f"Your resume lists {sample.resume_skill} while the job mentions {sample.jd_skill}. "
            "Clarify the specific tools and database/API work you actually performed without claiming unverified tools."
        )
    if pref_missing:
        suggestions.append(
            f"Optional/preferred skills not found: {', '.join(pref_missing[:4])}. These carry lower weight than required skills."
        )
    if exp_comparison.status == "undetermined":
        suggestions.append(
            "Add clear start and end dates (e.g., May 2024 – Aug 2024) to work entries so experience length can be verified."
        )
    elif exp_comparison.status == "partial":
        suggestions.append(
            "Highlight measurable outcomes and scope in your existing projects or internships to demonstrate readiness alongside your experience level."
        )
    if keyword_analysis.missing_keywords:
        suggestions.append(
            f"Consider whether your existing experience naturally covers role themes like {', '.join(keyword_analysis.missing_keywords[:4])} and describe those actual responsibilities clearly."
        )

    return {
        "overall_score": overall_score,
        "match_band": _match_band_for(overall_score),
        "category_scores": category_scores,
        "skills_comparison": skills_comparison,
        "experience_comparison": exp_comparison,
        "education_comparison": edu_comparison,
        "keyword_analysis": keyword_analysis,
        "objective_suggestions": suggestions,
    }
