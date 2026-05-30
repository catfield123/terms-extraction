"""Pytest configuration and shared fixtures."""

import pytest

from doc_extractor.schemas.extraction import AbbreviationItem, PageExtractionResult, TermItem

__all__ = ["FakeInferenceClient"]


class FakeInferenceClient:
    """Fake inference client for tests without GPU."""

    def __init__(self, result: PageExtractionResult | None = None) -> None:
        """Initialize with optional fixed result.

        Args:
            result: Result to return from extract_page.
        """
        self._result = result or PageExtractionResult(
            content_found=True,
            abbreviations=[AbbreviationItem(abbreviation="АС", expansion="автоматизированная система")],
            terms=[TermItem(term="термин", definition="определение", item_number="3.1")],
        )
        self.calls: list[bytes] = []

    async def extract_page(self, image_png: bytes) -> PageExtractionResult:
        """Return the configured extraction result.

        Args:
            image_png: PNG image bytes.

        Returns:
            Configured PageExtractionResult.
        """
        self.calls.append(image_png)
        return self._result


@pytest.fixture
def fake_inference_client() -> FakeInferenceClient:
    """Provide a fake inference client.

    Returns:
        FakeInferenceClient instance.
    """
    return FakeInferenceClient()
