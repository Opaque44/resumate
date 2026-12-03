"""Groq API client wrapper with safe configuration checks and error mapping."""

import logging
from collections.abc import Callable

import groq
from fastapi import status
from pydantic import BaseModel

from app.utils.llm_json import LlmJsonValidationError, parse_and_validate_json

logger = logging.getLogger(__name__)

PLACEHOLDER_API_KEYS = {"", "your_groq_api_key_here"}


class GroqServiceError(Exception):
    """Safe, user-facing error raised when Groq configuration or API calls fail."""

    def __init__(self, detail: str, status_code: int = status.HTTP_502_BAD_GATEWAY) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


class GroqClient:
    """Thin wrapper around the official Groq Python SDK."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float = 30.0,
        sdk_client: groq.Groq | None = None,
    ) -> None:
        cleaned_key = api_key.strip()
        cleaned_model = model.strip()

        if sdk_client is None and cleaned_key in PLACEHOLDER_API_KEYS:
            raise GroqServiceError(
                "Groq API key is not configured on the backend. Set GROQ_API_KEY first.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if not cleaned_model:
            raise GroqServiceError(
                "Groq model is not configured on the backend. Set GROQ_MODEL first.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        self._model = cleaned_model
        self._client = sdk_client or groq.Groq(
            api_key=cleaned_key,
            timeout=timeout_seconds,
            max_retries=1,
        )

    @property
    def model(self) -> str:
        """Return the configured Groq model identifier."""
        return self._model

    def _create_completion(
        self,
        *,
        messages: list[dict[str, str]],
        temperature: float,
        response_format: dict[str, str] | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """Execute a Groq chat completion and map SDK errors safely."""
        request_kwargs: dict[str, object] = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
        }
        if response_format is not None:
            request_kwargs["response_format"] = response_format
        if max_tokens is not None:
            request_kwargs["max_tokens"] = max_tokens

        try:
            completion = self._client.chat.completions.create(**request_kwargs)
        except groq.AuthenticationError as exc:
            logger.error("Groq authentication failed (HTTP 401).")
            raise GroqServiceError(
                "AI provider authentication failed. Please check the backend GROQ_API_KEY.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc
        except groq.PermissionDeniedError as exc:
            logger.error("Groq permission denied for configured credentials or model.")
            raise GroqServiceError(
                "AI provider denied access for the configured credentials or model.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc
        except (groq.NotFoundError, groq.BadRequestError) as exc:
            logger.error("Groq rejected model/request configuration for model=%s.", self._model)
            raise GroqServiceError(
                "The configured Groq model or request could not be processed. Verify GROQ_MODEL against supported Groq models.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc
        except groq.RateLimitError as exc:
            logger.warning("Groq rate limit exceeded.")
            raise GroqServiceError(
                "AI service rate limit reached. Please wait a moment and try again.",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            ) from exc
        except groq.APITimeoutError as exc:
            logger.warning("Groq API request timed out.")
            raise GroqServiceError(
                "The AI service timed out while processing your request. Please try again.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            ) from exc
        except (groq.APIConnectionError, groq.InternalServerError, groq.APIStatusError, groq.GroqError) as exc:
            logger.error("Groq service error: %s", type(exc).__name__)
            raise GroqServiceError(
                "The AI service is temporarily unavailable. Please try again later.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

        choices = getattr(completion, "choices", None) or []
        if not choices or not getattr(choices[0], "message", None):
            raise GroqServiceError(
                "AI service returned an empty response.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        content = choices[0].message.content
        if not content or not content.strip():
            raise GroqServiceError(
                "AI service returned empty content.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        return content.strip()

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int | None = None,
    ) -> str:
        """Request a JSON-formatted chat completion from Groq and return its text."""
        return self._create_completion(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.0,
            response_format={"type": "json_object"},
            max_tokens=max_tokens,
        )

    def complete_chat(
        self,
        *,
        messages: list[dict[str, str]],
        max_tokens: int | None = None,
    ) -> str:
        """Request a conversational response from Groq using supplied message turns."""
        return self._create_completion(
            messages=messages,
            temperature=0.2,
            response_format=None,
            max_tokens=max_tokens,
        )


def request_validated_json_or_fallback[ModelT: BaseModel](
    *,
    groq_client_factory: Callable[[], GroqClient],
    system_prompt: str,
    user_prompt: str,
    schema: type[ModelT],
    max_tokens: int,
    feature_name: str,
    fallback_context: str,
    caller_logger: logging.Logger,
) -> tuple[ModelT | None, str, str | None]:
    """Request and validate optional Groq JSON insights, falling back cleanly on failure."""
    try:
        groq_client = groq_client_factory()
        raw_response = groq_client.complete_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=max_tokens,
        )
        validated = parse_and_validate_json(raw_response, schema)
        return validated, "available", None
    except GroqServiceError as exc:
        caller_logger.warning(
            "%s unavailable (%s); returning %s.",
            feature_name,
            exc.status_code,
            fallback_context,
        )
        return (
            None,
            "unavailable",
            f"{feature_name} is currently unavailable ({exc.detail}). Showing {fallback_context}.",
        )
    except LlmJsonValidationError as exc:
        caller_logger.warning(
            "%s failed validation (%s); falling back to %s.",
            feature_name,
            exc.cause_name,
            fallback_context,
        )
        return (
            None,
            "unavailable",
            f"{feature_name} could not be validated cleanly. Showing {fallback_context}.",
        )
