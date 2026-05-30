"""Tests for extraction Pydantic schemas."""

import pytest

from doc_extractor.schemas.extraction import PageExtractionResult


def test_content_found_false_requires_empty_lists() -> None:
    """content_found=false must have empty abbreviations and terms."""
    result = PageExtractionResult(content_found=False, abbreviations=[], terms=[])
    assert result.content_found is False
    assert result.abbreviations == []
    assert result.terms == []


def test_content_found_false_rejects_non_empty_lists() -> None:
    """Validator rejects non-empty lists when content_found is false."""
    with pytest.raises(ValueError):
        PageExtractionResult.model_validate(
            {
                "content_found": False,
                "abbreviations": [{"abbreviation": "АС", "expansion": "система"}],
                "terms": [],
            }
        )


def test_content_found_true_allows_partial_lists() -> None:
    """content_found=true allows one list to be empty."""
    result = PageExtractionResult.model_validate(
        {
            "content_found": True,
            "abbreviations": [],
            "terms": [{"term": "термин", "definition": "определение", "item_number": None}],
        }
    )
    assert result.content_found is True
    assert len(result.terms) == 1
