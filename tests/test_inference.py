"""Tests for vLLM inference helpers."""

from doc_extractor.services.inference import extract_message_text, parse_extraction_response


def test_extract_message_text_returns_content() -> None:
    """Structured JSON comes from message.content."""
    message = type("Msg", (), {"content": '{"content_found": false}'})()
    assert extract_message_text(message) == '{"content_found": false}'


def test_extract_message_text_empty_when_no_content() -> None:
    """Missing content yields empty string."""
    message = type("Msg", (), {"content": None})()
    assert extract_message_text(message) == ""


def test_parse_extraction_response_validates_schema() -> None:
    """Valid JSON is parsed into PageExtractionResult."""
    result = parse_extraction_response('{"content_found": false, "abbreviations": [], "terms": []}')
    assert result.content_found is False
