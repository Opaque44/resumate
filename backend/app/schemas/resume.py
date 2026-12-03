"""Pydantic schemas for resume upload, extraction, and structured parsing."""

from pydantic import BaseModel, Field


class PersonalInfo(BaseModel):
    """Personal details and summary extracted from a resume."""

    name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    professional_summary: str | None = None


class SkillsInfo(BaseModel):
    """Categorized technical and general skills extracted from a resume."""

    general_skills: list[str] = Field(default_factory=list)
    programming_languages: list[str] = Field(default_factory=list)
    frameworks_and_tools: list[str] = Field(default_factory=list)


class EducationItem(BaseModel):
    """Single education entry from a resume."""

    institution: str | None = None
    degree: str | None = None
    field_of_study: str | None = None
    start_year: str | None = None
    end_year: str | None = None
    grade_or_cgpa: str | None = None


class WorkExperienceItem(BaseModel):
    """Single work experience entry from a resume."""

    company: str | None = None
    job_title: str | None = None
    employment_dates: str | None = None
    responsibilities: list[str] = Field(default_factory=list)


class ProjectItem(BaseModel):
    """Single project entry from a resume."""

    project_name: str | None = None
    description: str | None = None
    technologies_used: list[str] = Field(default_factory=list)


class CertificationItem(BaseModel):
    """Single certification entry from a resume."""

    certification_name: str | None = None
    issuing_organization: str | None = None
    date: str | None = None


class ResumeData(BaseModel):
    """Complete structured resume representation validated by Pydantic."""

    personal_info: PersonalInfo = Field(default_factory=PersonalInfo)
    skills: SkillsInfo = Field(default_factory=SkillsInfo)
    education: list[EducationItem] = Field(default_factory=list)
    work_experience: list[WorkExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    certifications: list[CertificationItem] = Field(default_factory=list)


class ResumeUploadResponse(BaseModel):
    """Structured response returned after PDF extraction, AI parsing, and session creation."""

    success: bool = True
    session_id: str
    filename: str
    extracted_text: str
    page_count: int = Field(ge=1)
    character_count: int = Field(ge=1)
    structured_resume: ResumeData


class SessionDeleteResponse(BaseModel):
    """Response returned after deleting an active resume session."""

    success: bool = True
    session_id: str
    message: str
