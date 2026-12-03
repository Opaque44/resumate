"""Shared helpers for extracting, parsing, and validating JSON responses from LLMs."""

import json
from typing import Literal

from pydantic import BaseModel, ValidationError

JsonFailureReason = Literal["malformed_json", "unexpected_structure", "schema_validation"]


class LlmJsonValidationError(Exception):
    """Raised when an LLM text response cannot be parsed or validated as a JSON object."""

    def __init__(
        self,
        detail: str,
        *,
        reason: JsonFailureReason,
        cause_name: str,
        error_count: int | None = None,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.reason = reason
        self.cause_name = cause_name
        self.error_count = error_count


def strip_json_code_fences(raw_text: str) -> str:
    """Remove optional surrounding markdown code fences around JSON output."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def parse_and_validate_json[ModelT: BaseModel](raw_text: str, schema: type[ModelT]) -> ModelT:
    """Strip markdown fences, parse a JSON object, and validate it against a Pydantic schema."""
    cleaned_json = strip_json_code_fences(raw_text)

    try:
        parsed_payload = json.loads(cleaned_json)
    except json.JSONDecodeError as exc:
        raise LlmJsonValidationError(
            "LLM output is not valid JSON.",
            reason="malformed_json",
            cause_name=type(exc).__name__,
        ) from exc

    if not isinstance(parsed_payload, dict):
        raise LlmJsonValidationError(
            "LLM output must be a JSON object.",
            reason="unexpected_structure",
            cause_name="ValueError",
        )

    try:
        return schema.model_validate(parsed_payload)
    except ValidationError as exc:
        raise LlmJsonValidationError(
            "LLM JSON object failed schema validation.",
            reason="schema_validation",
            cause_name=type(exc).__name__,
            error_count=exc.error_count(),
        ) from exc
