"""Extraction prompts and structured output schema binding."""

from typing import Any

from openai.lib._pydantic import to_strict_json_schema

from doc_extractor.schemas.extraction import PageExtractionResult

PROMPT_VERSION = "1"

EXTRACTION_INSTRUCTION = """Проанализируй изображение страницы документа.

Извлеки все записи из разделов «Сокращения» и/или «Термины и определения», если они присутствуют.

Если таких разделов на странице нет, отметь, что релевантного содержимого нет, и не добавляй записей.

Правила:
- Не выдумывай записи, которых нет на странице.
- Сокращения, термины и определения переписывай дословно с изображения.
- Номер пункта (например «3.1») указывай только если он явно указан на странице."""

EXTRACTION_RESPONSE_MODEL: type[PageExtractionResult] = PageExtractionResult


def build_json_schema_response_format() -> dict[str, Any]:
    """Build OpenAI-compatible json_schema response_format from the Pydantic model.

    Returns:
        response_format dict for chat.completions.create fallback.
    """
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "page_extraction",
            "schema": to_strict_json_schema(EXTRACTION_RESPONSE_MODEL),
            "strict": True,
        },
    }


__all__ = [
    "PROMPT_VERSION",
    "EXTRACTION_INSTRUCTION",
    "EXTRACTION_RESPONSE_MODEL",
    "build_json_schema_response_format",
]
