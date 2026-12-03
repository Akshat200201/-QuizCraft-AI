"""Gemini adapter over the official ``google-genai`` SDK.

Maps SDK responses/errors to the provider-neutral types in ``app.integrations.llm``.
Prompts and responses are never logged here (they may contain user documents).
"""

import asyncio
import logging
import time

import httpx
from google import genai
from google.genai import errors, types

from app.integrations.llm import (
    LLMAuthError,
    LLMBlockedError,
    LLMError,
    LLMRateLimitError,
    LLMRequest,
    LLMRequestError,
    LLMResponse,
    LLMTimeoutError,
    LLMTruncatedError,
    LLMUnavailableError,
)

logger = logging.getLogger(__name__)

_BLOCK_FINISH_REASONS = {"SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "RECITATION"}


def map_api_error(exc: errors.APIError) -> LLMError:
    code = getattr(exc, "code", None) or 0
    detail = f"http_status={code}"
    if code == 429:
        return LLMRateLimitError(detail)
    if code in (401, 403):
        return LLMAuthError(detail)
    if code == 408:
        return LLMTimeoutError(detail)
    if code >= 500:
        return LLMUnavailableError(detail)
    return LLMRequestError(detail)


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str) -> None:
        self.model = model
        # No SDK-level retries: retry policy is owned by the generation service.
        self._client = genai.Client(api_key=api_key)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        config = types.GenerateContentConfig(
            system_instruction=request.system_instruction,
            response_mime_type="application/json",
            response_json_schema=request.response_schema,
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
            candidate_count=1,
            http_options=types.HttpOptions(timeout=int(request.timeout_seconds * 1000)),
        )
        started = time.perf_counter()
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(
                    model=self.model, contents=request.user_content, config=config
                ),
                timeout=request.timeout_seconds + 5,
            )
        except TimeoutError as exc:
            raise LLMTimeoutError("asyncio_timeout") from exc
        except errors.APIError as exc:
            raise map_api_error(exc) from exc
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError(type(exc).__name__) from exc
        except httpx.TransportError as exc:
            raise LLMUnavailableError(type(exc).__name__) from exc
        finally:
            logger.info(
                "gemini_call",
                extra={
                    "model": self.model,
                    "duration_ms": round((time.perf_counter() - started) * 1000),
                },
            )
        return self._to_response(response)

    def _to_response(self, response: types.GenerateContentResponse) -> LLMResponse:
        feedback = response.prompt_feedback
        if feedback is not None and feedback.block_reason:
            raise LLMBlockedError(f"prompt_block={feedback.block_reason}")

        candidate = response.candidates[0] if response.candidates else None
        finish = (
            str(candidate.finish_reason.value) if candidate and candidate.finish_reason else None
        )
        if finish in _BLOCK_FINISH_REASONS:
            raise LLMBlockedError(f"finish_reason={finish}")
        if finish == "MAX_TOKENS":
            raise LLMTruncatedError("finish_reason=MAX_TOKENS")

        text = ""
        if candidate and candidate.content and candidate.content.parts:
            # Skip "thought" parts; keep only the answer text.
            text = "".join(
                p.text
                for p in candidate.content.parts
                if p.text and not getattr(p, "thought", False)
            )
        if not text.strip():
            raise LLMUnavailableError(f"empty_response finish_reason={finish}")

        usage = response.usage_metadata
        return LLMResponse(
            text=text,
            model=response.model_version or self.model,
            input_tokens=usage.prompt_token_count if usage else None,
            output_tokens=usage.candidates_token_count if usage else None,
            finish_reason=finish,
        )
