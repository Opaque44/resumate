"""Prompt boundary and sanitization helpers for untrusted user and document inputs."""

import re

DEFAULT_MAX_RESUME_CHARS = 30_000


def _wrap_untrusted_block(tag_name: str, content: str) -> str:
    """Wrap untrusted content in XML-style boundary tags and escape tag collisions case-insensitively."""
    pattern = re.compile(
        rf"<\s*(/?)\s*{re.escape(tag_name)}\b[^>]*>",
        re.IGNORECASE,
    )
    escaped = pattern.sub(
        lambda match: f"&lt;{match.group(1)}{tag_name}&gt;",
        content,
    )
    return f"<{tag_name}>\n{escaped}\n</{tag_name}>"


def wrap_untrusted_resume_text(
    resume_text: str,
    max_chars: int = DEFAULT_MAX_RESUME_CHARS,
) -> str:
    """Wrap resume text in explicit boundary tags so the LLM treats it as data only."""
    cleaned = resume_text.replace("\x00", "").strip()
    if len(cleaned) > max_chars:
        cleaned = f"{cleaned[:max_chars]}\n[TRUNCATED DUE TO LENGTH]"
    return _wrap_untrusted_block("resume_text", cleaned)


def wrap_untrusted_structured_resume(structured_json: str) -> str:
    """Wrap serialized structured resume JSON in explicit untrusted boundary tags."""
    cleaned = structured_json.replace("\x00", "").strip()
    return _wrap_untrusted_block("structured_resume", cleaned)


def wrap_untrusted_user_question(question: str) -> str:
    """Wrap a user question in boundary tags to isolate it from system instructions."""
    cleaned = question.replace("\x00", "").strip()
    return _wrap_untrusted_block("user_question", cleaned)


def wrap_untrusted_job_description(
    job_description: str,
    max_chars: int = 15_000,
) -> str:
    """Wrap a pasted job description in explicit boundary tags as untrusted input."""
    cleaned = job_description.replace("\x00", "").strip()
    if len(cleaned) > max_chars:
        cleaned = f"{cleaned[:max_chars]}\n[TRUNCATED DUE TO LENGTH]"
    return _wrap_untrusted_block("job_description", cleaned)


def wrap_untrusted_text_field(tag_name: str, value: str) -> str:
    """Wrap a short untrusted metadata string (e.g., job title or company) in boundary tags."""
    cleaned = value.replace("\x00", "").strip()
    return _wrap_untrusted_block(tag_name, cleaned)
