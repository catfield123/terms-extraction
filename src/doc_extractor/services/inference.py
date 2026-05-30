"""vLLM inference client using OpenAI-compatible structured output."""

import base64
import json
import logging
import time
from typing import cast

import httpx
from openai import APITimeoutError, AsyncOpenAI
from openai.types.chat import ChatCompletionUserMessageParam
from openai.types.chat.completion_create_params import ResponseFormat

from doc_extractor.config import Settings
from doc_extractor.exceptions import ExtractionParseError, InferenceTimeoutError
from doc_extractor.prompts import (
    EXTRACTION_INSTRUCTION,
    EXTRACTION_RESPONSE_MODEL,
    PROMPT_VERSION,
    build_json_schema_response_format,
)
from doc_extractor.schemas.extraction import PageExtractionResult

__all__ = ["VllmInferenceClient", "parse_extraction_response"]

logger = logging.getLogger(__name__)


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

    async def _call_structured_parse(self, image_url: str) -> PageExtractionResult:
        """Call vLLM using OpenAI structured output with a Pydantic schema.

        Args:
            image_url: Data URI for the page image.

        Returns:
            Parsed and validated extraction result.

        Raises:
            ExtractionParseError: If the model response cannot be parsed.
            InferenceTimeoutError: If the request times out.
        """
        try:
            completion = await self._client.beta.chat.completions.parse(
                model=self._settings.vllm_model,
                messages=_build_messages(image_url),
                response_format=EXTRACTION_RESPONSE_MODEL,
                temperature=0,
                max_tokens=self._settings.vllm_max_tokens,
            )
        except APITimeoutError as exc:
            msg = "Inference request timed out"
            raise InferenceTimeoutError(msg) from exc

        message = completion.choices[0].message
        if message.parsed is not None:
            return message.parsed

        if message.content:
            return parse_extraction_response(message.content)

        msg = "Model returned empty structured output"
        raise ExtractionParseError(msg)

    async def _call_json_schema_fallback(self, image_url: str) -> PageExtractionResult:
        """Fallback request using explicit json_schema response_format dict.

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
            )
        except APITimeoutError as exc:
            msg = "Inference request timed out"
            raise InferenceTimeoutError(msg) from exc

        content = response.choices[0].message.content or ""
        return parse_extraction_response(content)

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
                if attempt == 1:
                    result = await self._call_structured_parse(image_url)
                else:
                    result = await self._call_json_schema_fallback(image_url)
            except InferenceTimeoutError:
                raise
            except ExtractionParseError as exc:
                last_error = exc
                logger.warning("Parse failed on attempt %d/%d: %s", attempt, attempts, exc)
                continue
            except Exception as exc:
                logger.warning(
                    "Structured parse failed on attempt %d/%d, using json_schema fallback: %s",
                    attempt,
                    attempts,
                    exc,
                )
                try:
                    result = await self._call_json_schema_fallback(image_url)
                except ExtractionParseError as parse_exc:
                    last_error = parse_exc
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
