"""Pydantic schemas for resume-grounded chat requests and responses."""

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatRequest(BaseModel):
    """Incoming chat question bound to an existing resume session."""

    model_config = ConfigDict(extra="ignore")

    session_id: str = Field(..., description="Unique session identifier from resume upload.")
    question: str = Field(..., description="User question about the uploaded resume.")

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, value: str) -> str:
        """Ensure session_id is non-empty after trimming whitespace."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("session_id must not be empty.")
        return cleaned

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        """Ensure question is non-empty after trimming whitespace."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("question must not be empty.")
        return cleaned


class ChatResponse(BaseModel):
    """Answer returned by the resume-grounded AI assistant."""

    session_id: str
    answer: str
