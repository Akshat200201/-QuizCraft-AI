"""Provider-neutral LLM interface. Business logic depends on this, never on an SDK."""

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class LLMRequest:
    system_instruction: str
    user_content: str
    response_schema: dict[str, Any]
    temperature: float
    max_output_tokens: int
    timeout_seconds: float


@dataclass(frozen=True)
class LLMResponse:
    text: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    finish_reason: str | None = None


class LLMError(Exception):
    """Provider failure with a stable code and a user-safe message."""

    code = "provider_error"
    retryable = False
    safe_message = "The AI service could not complete the request."

    def __init__(self, detail: str = "") -> None:
        # ``detail`` is for sanitized server logs only; never shown to users.
        self.detail = detail
        super().__init__(f"{self.code}: {detail}" if detail else self.code)


class LLMTimeoutError(LLMError):
    code = "provider_timeout"
    retryable = True
    safe_message = "The AI service took too long to respond."


class LLMRateLimitError(LLMError):
    code = "provider_rate_limited"
    retryable = True
    safe_message = "The AI service is busy right now (rate limit or quota reached)."


class LLMUnavailableError(LLMError):
    code = "provider_unavailable"
    retryable = True
    safe_message = "The AI service is temporarily unavailable."


class LLMRequestError(LLMError):
    code = "provider_request_rejected"
    safe_message = "The AI service rejected the request."


class LLMAuthError(LLMError):
    code = "provider_auth_failed"
    safe_message = "AI generation is not available because the service is misconfigured."


class LLMBlockedError(LLMError):
    code = "content_blocked"
    safe_message = (
        "The AI service declined to generate questions for this content. "
        "Try rephrasing the topic or using different material."
    )


class LLMNotConfiguredError(LLMError):
    code = "provider_not_configured"
    safe_message = "AI generation is not configured on this server."


class LLMTruncatedError(LLMError):
    code = "output_truncated"
    retryable = True
    safe_message = "The AI response was incomplete."


class LLMProvider(Protocol):
    name: str
    model: str

    async def generate(self, request: LLMRequest) -> LLMResponse: ...
