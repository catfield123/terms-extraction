"""vLLM inference client using OpenAI-compatible structured output."""

import base64
import json
import logging
import time
from typing import Any, cast

import httpx
from openai import APITimeoutError, AsyncOpenAI
from openai.types.chat import ChatCompletionUserMessageParam
from openai.types.chat.completion_create_params import ResponseFormat

from doc_extractor.config import Settings
from doc_extractor.exceptions import ExtractionParseError, InferenceTimeoutError
from doc_extractor.prompts import (
    EXTRACTION_INSTRUCTION,
    PROMPT_VERSION,
    build_json_schema_response_format,
)
from doc_extractor.schemas.extraction import PageExtractionResult

__all__ = [
    "VLLM_REQUEST_EXTRA_BODY",
    "VllmInferenceClient",
    "extract_message_text",
    "parse_extraction_response",
]

logger = logging.getLogger(__name__)

# Qwen3.5: disable thinking — we need plain JSON in message.content, not chain-of-thought.
VLLM_REQUEST_EXTRA_BODY: dict[str, Any] = {"chat_template_kwargs": {"enable_thinking": False}}


def parse_extraction_response(raw: str) -> PageExtractionResult:
    """Parse and validate raw JSON from the model.

    Args:
        raw: Raw JSON string from the model response.

    Returns:
        Validated page extraction result.

    Raises:
        ExtractionParseError: If JSON is invalid or fails schema validation.
    """
    try:
        return PageExtractionResult.model_validate_json(raw)
    except (json.JSONDecodeError, ValueError) as exc:
        msg = f"Failed to parse extraction response: {exc}"
        raise ExtractionParseError(msg) from exc


def extract_message_text(message: object) -> str:
    """Return model output text from a chat completion message.

    Args:
        message: Chat completion message from the API.

    Returns:
        Text payload to parse as JSON, or empty string.
    """
    content = getattr(message, "content", None) or ""
    return content if isinstance(content, str) else ""


def _build_messages(image_url: str) -> list[ChatCompletionUserMessageParam]:
    """Build chat messages for a page extraction request.

    Args:
        image_url: Data URI for the page image.

    Returns:
        Messages list for the chat completions API.
    """
    return [
        ChatCompletionUserMessageParam(
            role="user",
            content=[
                {"type": "text", "text": EXTRACTION_INSTRUCTION},
                {"type": "image_url", "image_url": {"url": image_url}},
            ],
        )
    ]


class VllmInferenceClient:
    """Async vLLM client for page-level structured extraction."""

    def __init__(
        self,
        settings: Settings,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        """Initialize the inference client.

        Args:
            settings: Application settings.
            http_client: Shared httpx client from ``get_vllm_http_client()`` (TLS), or None.
        """
        self._settings = settings
        if http_client is not None:
            self._client = AsyncOpenAI(
                base_url=settings.vllm_base_url,
                api_key="not-needed",
                timeout=settings.vllm_timeout_sec,
                http_client=http_client,
            )
        else:
            self._client = AsyncOpenAI(
                base_url=settings.vllm_base_url,
                api_key="not-needed",
                timeout=settings.vllm_timeout_sec,
            )

    async def _call_json_schema(self, image_url: str) -> PageExtractionResult:
        """Call vLLM chat completions with json_schema structured output.

        Uses the standard OpenAI-compatible endpoint supported by vLLM 0.20+.

        Args:
            image_url: Data URI for the page image.

        Returns:
            Parsed and validated extraction result.

        Raises:
            ExtractionParseError: If the model response cannot be parsed.
            InferenceTimeoutError: If the request times out.
        """
        try:
            response = await self._client.chat.completions.create(
                model=self._settings.vllm_model,
                messages=_build_messages(image_url),
                response_format=cast(
                    ResponseFormat,
                    build_json_schema_response_format(),
                ),
                temperature=0,
                max_tokens=self._settings.vllm_max_tokens,
                extra_body=VLLM_REQUEST_EXTRA_BODY,
            )
        except APITimeoutError as exc:
            msg = "Inference request timed out"
            raise InferenceTimeoutError(msg) from exc

        raw = extract_message_text(response.choices[0].message)
        if not raw:
            msg = "Model returned empty structured output"
            raise ExtractionParseError(msg)
        return parse_extraction_response(raw)

    async def extract_page(self, image_png: bytes) -> PageExtractionResult:
        """Extract terms and abbreviations from a page image.

        Args:
            image_png: PNG-encoded page image.

        Returns:
            Validated extraction result.

        Raises:
            ExtractionParseError: If parsing fails after retries.
            InferenceTimeoutError: If the request times out.
        """
        encoded = base64.b64encode(image_png).decode("ascii")
        image_url = f"data:image/png;base64,{encoded}"
        logger.debug("Using extraction prompt version %s", PROMPT_VERSION)
        attempts = self._settings.vllm_max_retries + 1
        last_error: Exception | None = None

        for attempt in range(1, attempts + 1):
            started = time.perf_counter()
            try:
                result = await self._call_json_schema(image_url)
            except InferenceTimeoutError:
                raise
            except ExtractionParseError as exc:
                last_error = exc
                logger.warning("Parse failed on attempt %d/%d: %s", attempt, attempts, exc)
                continue

            elapsed = time.perf_counter() - started
            logger.info(
                "Inference completed in %.2fs (attempt %d/%d)",
                elapsed,
                attempt,
                attempts,
            )
            logger.info(
                "Extraction: content_found=%s abbreviations=%d terms=%d",
                result.content_found,
                len(result.abbreviations),
                len(result.terms),
            )
            return result

        assert last_error is not None
        raise last_error
