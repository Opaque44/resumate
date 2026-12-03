"""Focused unit tests for shared LLM JSON extraction, parsing, and fallback helpers."""

import logging
from types import SimpleNamespace

import pytest

from app.schemas.ats import AtsQualitativeFeedback
from app.schemas.job_match import JobMatchAiInsights
from app.services.groq_client import (
    GroqClient,
    GroqServiceError,
    request_validated_json_or_fallback,
)
from app.utils.llm_json import (
    LlmJsonValidationError,
    parse_and_validate_json,
    strip_json_code_fences,
)


def test_strip_json_code_fences_handles_plain_and_fenced_inputs() -> None:
    """Markdown code fences are stripped while plain JSON passes through unchanged."""
    assert strip_json_code_fences('  {"a": 1}  ') == '{"a": 1}'
    assert strip_json_code_fences('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert strip_json_code_fences('```\n{"a": 1}\n```') == '{"a": 1}'


def test_parse_and_validate_json_accepts_fenced_valid_schema() -> None:
    """Fenced JSON objects matching the schema parse into the Pydantic model."""
    raw = (
        '```json\n'
        '{\n'
        '  "strengths": ["Clear API design"],\n'
        '  "areas_for_improvement": ["Add latency metrics"],\n'
        '  "actionable_recommendations": ["Quantify throughput"]\n'
        '}\n'
        '```'
    )
    result = parse_and_validate_json(raw, AtsQualitativeFeedback)
    assert isinstance(result, AtsQualitativeFeedback)
    assert result.strengths == ["Clear API design"]
    assert result.areas_for_improvement == ["Add latency metrics"]


def test_parse_and_validate_json_raises_typed_errors() -> None:
    """Malformed JSON, non-object JSON, and schema mismatches map to explicit reasons."""
    with pytest.raises(LlmJsonValidationError) as malformed_exc:
        parse_and_validate_json("{bad json", AtsQualitativeFeedback)
    assert malformed_exc.value.reason == "malformed_json"
    assert malformed_exc.value.cause_name == "JSONDecodeError"

    with pytest.raises(LlmJsonValidationError) as non_dict_exc:
        parse_and_validate_json('["not", "an", "object"]', AtsQualitativeFeedback)
    assert non_dict_exc.value.reason == "unexpected_structure"
    assert non_dict_exc.value.cause_name == "ValueError"

    with pytest.raises(LlmJsonValidationError) as schema_exc:
        parse_and_validate_json('{"strengths": "should-be-a-list"}', AtsQualitativeFeedback)
    assert schema_exc.value.reason == "schema_validation"
    assert schema_exc.value.cause_name == "ValidationError"
    assert (schema_exc.value.error_count or 0) >= 1


def test_request_validated_json_or_fallback_handles_success_and_failures() -> None:
    """Advisory fallback helper handles valid JSON, validation failures, and Groq errors."""
    test_logger = logging.getLogger("test_llm_json")
    valid_payload = (
        '```json\n'
        '{"overall_interpretation": "Good backend match.", '
        '"experience_notes": null, "education_notes": null, '
        '"improvement_suggestions": ["Highlight Docker work"]}\n'
        '```'
    )
    fake_sdk = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content=valid_payload))]
                )
            )
        )
    )
    model, status_str, notice = request_validated_json_or_fallback(
        groq_client_factory=lambda: GroqClient(
            api_key="test-key", model="test-model", sdk_client=fake_sdk
        ),
        system_prompt="sys",
        user_prompt="user",
        schema=JobMatchAiInsights,
        max_tokens=256,
        feature_name="AI qualitative interpretation",
        fallback_context="deterministic comparison only",
        caller_logger=test_logger,
    )
    assert isinstance(model, JobMatchAiInsights)
    assert status_str == "available"
    assert notice is None

    # Schema-invalid JSON falls back cleanly without raising.
    bad_sdk = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content="[]"))]
                )
            )
        )
    )
    model_bad, status_bad, notice_bad = request_validated_json_or_fallback(
        groq_client_factory=lambda: GroqClient(
            api_key="test-key", model="test-model", sdk_client=bad_sdk
        ),
        system_prompt="sys",
        user_prompt="user",
        schema=JobMatchAiInsights,
        max_tokens=256,
        feature_name="AI qualitative interpretation",
        fallback_context="deterministic comparison only",
        caller_logger=test_logger,
    )
    assert model_bad is None
    assert status_bad == "unavailable"
    assert notice_bad == (
        "AI qualitative interpretation could not be validated cleanly. "
        "Showing deterministic comparison only."
    )

    # GroqServiceError falls back cleanly with the error detail.
    def _failing_factory():
        raise GroqServiceError("Rate limited", status_code=429)

    model_err, status_err, notice_err = request_validated_json_or_fallback(
        groq_client_factory=_failing_factory,
        system_prompt="sys",
        user_prompt="user",
        schema=JobMatchAiInsights,
        max_tokens=256,
        feature_name="AI qualitative interpretation",
        fallback_context="deterministic comparison only",
        caller_logger=test_logger,
    )
    assert model_err is None
    assert status_err == "unavailable"
    assert notice_err == (
        "AI qualitative interpretation is currently unavailable (Rate limited). "
        "Showing deterministic comparison only."
    )
